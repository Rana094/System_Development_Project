"""Source-format fixtures only. Never import, connect to or execute original code."""
from dataclasses import replace
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'backend'))
from monitoring import create_app
from monitoring.config import load_settings
from monitoring.application.config import ApplicationConfig,OwnerGrant,load_application
from monitoring.application.sources import Publication,SourceUnavailable,sealed_read,strict_json,TABLES_FIELDS
from monitoring.application.cache import DatasetCacheAdapter
from monitoring.application.jobs import JobApplicationAdapter
from monitoring.application.artifacts import TrainingArtifactAdapter

TOKEN='owner-alice-test-'+'a'*40
BOB='owner-bob-test-'+'b'*40
AT=int(time.time());NS=AT*10**9
DATASET='ds_'+'a'*32
SECRET='NEVER_EXPOSE_LEASE_TOKEN_OR_PRIVATE_PATH'


def canonical(value):return (json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False)+'\n').encode()
def sha(value):return hashlib.sha256(value).hexdigest()


def table(db,name,extras=()):
    # Bounded representative columns from the inspected production schema, not original imports.
    integer={'head_version','version','enabled','retired','cache_epoch','epoch_high_water','last_sequence','has_full_snapshot','inventory_sequence','size_bytes','verified_bytes','retry_count','max_retries','return_code','attempt_number','attempt_id','rank','global_step','completed','checkpoint_size_bytes','id'}
    real={'created_at','scheduled_at','started_at','finished_at','updated_at','event_time','checkpoint_updated_at'}
    columns=[]
    for field in sorted(TABLES_FIELDS[name]|set(extras)):
        kind='BLOB' if field=='canonical' else 'INTEGER' if field in integer or field.endswith('_ns') else 'REAL' if field in real else 'TEXT'
        columns.append('"'+field+'" '+kind+(' PRIMARY KEY' if field=='job_id' and name=='jobs' else ''))
    db.execute('CREATE TABLE '+name+' ('+','.join(columns)+')')

def insert(db,name,**values):
    db.execute('INSERT INTO '+name+' ('+','.join(values)+') VALUES ('+','.join('?' for _ in values)+')',tuple(values.values()))


def jobs_image():
    db=sqlite3.connect(':memory:')
    for name in ('jobs','job_attempts','job_ranks','recovery_events','hybrid_checkpoint_publications'):table(db,name,('storage_path','error') if name=='jobs' else ())
    for identity,owner,status in [('own-job','alice','RUNNING'),('other-job','bob','COMPLETED'),('unmapped-job',None,'RUNNING')]:
        insert(db,'jobs',job_id=identity,owner=owner,status=status,job_type='custom',node_id='pi01',created_at=AT-100,started_at=AT-90,updated_at=AT-2,retry_count=0,max_retries=2,storage_path=SECRET,error=SECRET,job_config=json.dumps({'password':SECRET}),queue_reason='recorded queue wait')
        insert(db,'job_attempts',job_id=identity,attempt_id=1,attempt_number=1,node_id='pi01',status=status,started_at=AT-90)
        for rank,node in enumerate(('pi01','pi02','pi03')):insert(db,'job_ranks',job_id=identity,retry_count=0,rank=rank,node_id=node,status=status)
        insert(db,'recovery_events',id=1 if owner=='alice' else 2,job_id=identity,event_type='CHECKPOINT_SYNC',node_id='pi01',event_time=AT-3,details_json=json.dumps({'attempt_token':SECRET,'checkpoint_path':SECRET}))
        insert(db,'hybrid_checkpoint_publications',publication_id=identity+'-cp',job_id=identity,owner=owner,retry_count=0,attempt_id=1,worker_id='pi01',kind='ddp',phase='COMMITTED',size_bytes=2000000,global_step=40,completed=0,created_at_ns=NS-4*10**9,updated_at_ns=NS-3*10**9,metadata_json=json.dumps({'token':SECRET}))
    db.commit();raw=db.serialize();db.close();return raw


def registry_image():
    db=sqlite3.connect(':memory:')
    for name in ('storage_artifacts','storage_manifests','storage_manifest_entries','storage_datasets','storage_dataset_versions','cache_registry_workers','cache_registry_sessions','cache_registry_identities','cache_registry_entries','cache_registry_events'):table(db,name)
    files=[dict(path='train.bin',type='file',sha256='a'*64,size_bytes=500000000),dict(path='labels.bin',type='file',sha256='b'*64,size_bytes=2000000),dict(path='alias/train.bin',type='file',sha256='a'*64,size_bytes=500000000)]
    for owner,identity in [('alice',DATASET),('bob','ds_'+'b'*32)]:
        manifest=dict(schema_version=1,kind='dataset-manifest',dataset_id=identity,version=1,owner=owner,previous_manifest_sha256=None,entries=files)
        raw=canonical(manifest);digest=sha(raw)
        insert(db,'storage_datasets',dataset_id=identity,owner=owner,head_version=1)
        insert(db,'storage_dataset_versions',dataset_id=identity,version=1,manifest_sha256=digest)
        insert(db,'storage_manifests',sha256=digest,kind='dataset-manifest',canonical=raw)
        for row in files:insert(db,'storage_manifest_entries',manifest_sha256=digest,path=row['path'],type='file',artifact_sha256=row['sha256'],size_bytes=row['size_bytes'])
    for digest,size in [('a'*64,500000000),('b'*64,2000000)]:insert(db,'storage_artifacts',sha256=digest,size_bytes=size)
    for index,worker in enumerate(('pi01','pi02','pi03')):
        insert(db,'cache_registry_workers',worker_id=worker,auth_principal=worker,auth_state='ENROLLED',enabled=1,last_seen_ns=NS)
        insert(db,'cache_registry_identities',cache_id=worker+'-cache',worker_id=worker,epoch_high_water=1,retired=0)
        insert(db,'cache_registry_sessions',session_id=worker+'-session',worker_id=worker,cache_id=worker+'-cache',cache_epoch=1,controller_epoch='controller-current',auth_principal=worker,authenticated_at_ns=NS-20*10**9,state='ACTIVE',last_sequence=2,has_full_snapshot=1,inventory_updated_at_ns=NS,fresh_until_ns=NS+15*10**9,last_seen_ns=NS,created_at_ns=NS-20*10**9)
        for digest,size in ([('a'*64,500000000),('b'*64,2000000)] if index==0 else [('a'*64,500000000)] if index==1 else []):
            insert(db,'cache_registry_entries',session_id=worker+'-session',worker_id=worker,cache_id=worker+'-cache',cache_epoch=1,sha256=digest,size_bytes=size,state='VERIFIED',verified_bytes=size,inventory_sequence=2,last_verified_at_ns=NS,updated_at_ns=NS)
    db.commit();raw=db.serialize();db.close();return raw


class ApplicationDataTests(unittest.TestCase):
    def setUp(self):
        (ROOT/'var/tests').mkdir(parents=True,exist_ok=True)
        self.temp=tempfile.TemporaryDirectory(dir=ROOT/'var/tests');self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name)
        self.source=self.root/'published';self.source.mkdir()
        self.config=ApplicationConfig(True,self.source,'publication.json',30,(OwnerGrant('alice',TOKEN,time.time()+3600),OwnerGrant('bob',BOB,time.time()+3600)))
        self.data=dict(schema_version=1,generation='g1',published_at=AT,sources={},artifacts=[])
        self.write_source('jobs',jobs_image());self.write_source('registry',registry_image());self.publish()
        self.profile=self.root/'profile.json';self.profile.write_text(json.dumps(dict(schema_version=1,enabled=True,root=str(self.source.relative_to(ROOT)),publication='publication.json',max_age_seconds=30,authorization='operator-provisioned-owner-grants',grants=[dict(owner='alice',token_env='TEST_OWNER_ALICE',expires_at='2035-01-01T00:00:00Z'),dict(owner='bob',token_env='TEST_OWNER_BOB',expires_at='2035-01-01T00:00:00Z')])))
        self.values=dict(TESTING=True,MONITORING_MODE='live',MONITORING_DATABASE=self.root/'monitor.sqlite3',MONITORING_APPLICATION_SOURCES=str(self.profile),TEST_OWNER_ALICE=TOKEN,TEST_OWNER_BOB=BOB)
        self.app=create_app(self.values);self.client=self.app.test_client()
    def write_source(self,kind,raw,captured=AT):
        path=self.source/(kind+'.sqlite3');path.write_bytes(raw)
        self.data['sources'][kind]=dict(path=path.name,sha256=sha(raw),captured_at=captured,format='sqlite-rollback-image',**({'controller_epoch':'controller-current'} if kind=='registry' else {}))
    def publish(self):
        candidate=self.source/'next.json';candidate.write_text(json.dumps(self.data));candidate.replace(self.source/'publication.json')
    def mutate(self,kind,sql,args=()):
        db=sqlite3.connect(':memory:');db.deserialize((self.source/(kind+'.sqlite3')).read_bytes());db.execute(sql,args);db.commit();self.write_source(kind,db.serialize());db.close();self.publish()
    def pub(self):return Publication(self.config,clock=lambda:AT)
    def get(self,path,token=TOKEN,client=None):return (client or self.client).get('/api/monitoring/v1/live/application/'+path,headers={'Authorization':'Bearer '+token})
    def artifact(self,kind,profile,data,rank=None,owner='alice',job_id='own-job'):
        path='artifact-'+str(len(self.data['artifacts']))+'.txt';raw=data if isinstance(data,bytes) else json.dumps(data).encode();(self.source/path).write_bytes(raw)
        descriptor=dict(owner=owner,job_id=job_id,kind=kind,profile=profile,path=path,sha256=sha(raw),captured_at=AT)
        if rank is not None:descriptor['rank']=rank
        self.data['artifacts'].append(descriptor);self.publish();return descriptor
    def coverage(self):return DatasetCacheAdapter(self.pub()).snapshot('alice')['items'][0]

    def test_dataset_distribution_and_deduplicated_aliases(self):
        value=self.coverage();self.assertEqual(value['required_bytes'],502000000);self.assertEqual(value['unique_files'],2)
        self.assertEqual([w['cached_bytes'] for w in value['workers']],[502000000,500000000,0]);self.assertEqual([w['complete'] for w in value['workers']],[True,False,False])
        self.assertEqual(value['chunk_coverage']['status'],'NOT_INSTRUMENTED');self.assertEqual(len(value['files']),3)
    def test_registry_unavailable(self):
        (self.source/'registry.sqlite3').unlink();response=self.get('datasets');self.assertEqual(response.status_code,503)
        self.assertEqual(self.get('sources').json['data']['items'][0]['status'],'UNAVAILABLE')
    def test_job_db_unavailable(self):
        (self.source/'jobs.sqlite3').unlink();self.assertEqual(self.get('jobs').status_code,503)
        self.assertEqual(self.get('session').status_code,200)
    def test_owner_filter_all_children_and_cross_owner_404(self):
        self.assertEqual([j['job_id'] for j in self.get('jobs').json['data']['items']],['own-job'])
        for section in ('','/training','/checkpoints','/recovery','/scheduler'):
            self.assertEqual(self.get('jobs/other-job'+section).status_code,404)
            self.assertEqual(self.get('jobs/unmapped-job'+section).status_code,404)
        self.assertEqual(self.get('jobs/own-job',BOB).status_code,404)
        self.assertEqual([d['id'] for d in self.get('datasets').json['data']['items']],[DATASET])
        self.assertEqual(self.get('datasets/ds_'+'b'*32).status_code,404)
    def test_safe_job_projection_and_ddp_mapping(self):
        result=self.get('jobs/own-job');self.assertEqual(result.status_code,200)
        data=result.json['data'];self.assertEqual([r['rank'] for r in data['ranks']['items']],[0,1,2])
        self.assertNotIn(SECRET,result.get_data(as_text=True));self.assertNotIn('job_config',data['job']);self.assertNotIn('owner',data['job'])
    def test_partial_and_missing_columns(self):
        db=sqlite3.connect(':memory:');db.execute('CREATE TABLE jobs(job_id TEXT,owner TEXT,status TEXT)');insert(db,'jobs',job_id='partial',owner='alice',status='QUEUED');db.commit();self.write_source('jobs',db.serialize());db.close();self.publish()
        result=self.get('jobs/partial').json['data'];self.assertEqual(result['job']['record_status'],'PARTIAL_RECORD');self.assertIsNone(result['job']['started_at']);self.assertEqual(result['ranks']['status'],'NOT_INSTRUMENTED')
        self.assertEqual(self.get('jobs/partial/checkpoints').json['data']['checkpoints']['status'],'NOT_INSTRUMENTED')
    def test_missing_ownership_schema_fails_closed(self):
        self.mutate('jobs','ALTER TABLE jobs RENAME COLUMN owner TO old_owner');self.assertEqual(self.get('jobs').status_code,503)
    def test_filters_and_query_injection(self):
        self.assertEqual(self.get('jobs?status=COMPLETED').json['data']['items'],[])
        self.assertEqual(self.get("jobs?status=%27%20OR%201=1--").json['data']['items'],[])
        for query in ('owner=bob','path=../../controller/jobs.db','limit=999','status=a&status=b'):
            self.assertEqual(self.get('jobs?'+query).status_code,400)
    def test_live_updates_detect_new_publication(self):
        self.assertEqual(self.get('jobs/own-job').json['data']['job']['status'],'RUNNING')
        self.mutate('jobs',"UPDATE jobs SET status='COMPLETED' WHERE job_id='own-job'");self.data['generation']='g2';self.publish()
        value=self.get('jobs/own-job').json['data'];self.assertEqual(value['job']['status'],'COMPLETED');self.assertEqual(value['source']['generation'],'g2')
    def test_worker_disconnection_is_unknown_not_zero_or_job_failure(self):
        self.mutate('registry',"UPDATE cache_registry_sessions SET state='STALE' WHERE worker_id='pi02'")
        value=self.coverage()['workers'][1];self.assertIsNone(value['cached_bytes']);self.assertIsNone(value['complete'])
        self.assertEqual(self.get('jobs/own-job').json['data']['job']['status'],'RUNNING')
    def test_expired_inventory_and_controller_epoch(self):
        self.mutate('registry',"UPDATE cache_registry_sessions SET fresh_until_ns=? WHERE worker_id='pi01'",(NS-1,))
        self.assertIsNone(self.coverage()['workers'][0]['cached_bytes'])
        self.data['sources']['registry'].pop('controller_epoch');self.publish()
        self.assertTrue(all(w['cached_bytes'] is None for w in self.coverage()['workers']))
    def test_stale_capture_cannot_be_renewed_by_publication_or_mtime(self):
        self.data['sources']['jobs']['captured_at']=AT-31;self.publish();os.utime(self.source/'jobs.sqlite3',None)
        self.assertEqual(self.get('jobs').json['data']['status'],'STALE');self.assertEqual(self.get('jobs/own-job').status_code,503)
        self.data['sources']['registry']['captured_at']=AT-31;self.publish()
        self.assertEqual(self.get('datasets').json['data']['items'],[])
    def test_manifest_tampering_and_missing_artifact_size_do_not_claim_coverage(self):
        self.mutate('registry',"UPDATE storage_manifest_entries SET size_bytes=1 WHERE path='labels.bin'")
        value=self.coverage();self.assertEqual(value['status'],'PARTIAL_RECORD');self.assertIsNone(value['required_bytes']);self.assertEqual(value['workers'],[])
    def test_unverified_partial_bytes_not_coverage(self):
        self.mutate('registry',"UPDATE cache_registry_entries SET state='UNVERIFIED',verified_bytes=1000000 WHERE worker_id='pi01' AND sha256=?",('b'*64,))
        self.assertIsNone(self.coverage()['workers'][0]['cached_bytes'])
    def test_no_cache_hit_or_eviction_reason_invention(self):
        result=self.get('datasets').json['data'];self.assertEqual(result['hit_counts']['status'],'NOT_INSTRUMENTED');self.assertIsNone(result['hit_ratio']['value'])
        self.assertEqual(result['items'][0]['eviction_history']['status'],'NOT_INSTRUMENTED')
    def test_checkpoint_journal_and_recovery_safe_headers(self):
        item=self.get('jobs/own-job/checkpoints').json['data']['checkpoints']['items'][0]
        self.assertTrue(item['recorded_committed']);self.assertIsNone(item['trainer_restored']);self.assertEqual(item['global_step'],40)
        result=self.get('jobs/own-job/recovery');self.assertNotIn(SECRET,result.get_data(as_text=True));self.assertEqual(result.json['data']['events']['items'][0]['kind'],'CHECKPOINT_SYNC')
    def test_scheduler_missing_history_reasons_and_sync(self):
        value=self.get('jobs/own-job/scheduler').json['data']
        for key in ('decisions','reasons','synchronization_seconds'):self.assertEqual(value[key]['status'],'NOT_INSTRUMENTED')
        self.assertEqual(value['decisions']['items'],[])
    def test_checkpoint_example_final_mse_keeps_its_semantics(self):
        self.artifact('example-summary','checkpoint-example-v1',dict(job_id='own-job',training_steps=30,final_mse=.04))
        summary=self.get('jobs/own-job/training').json['data']['training']['summaries'][0]
        self.assertEqual(summary['final_mse']['value'],.04);self.assertIsNone(summary['final_loss']['value'])
    def test_final_summary_is_not_history(self):
        self.artifact('example-summary','classification-v1',dict(job_id='own-job',training_steps=50,final_loss=.4,training_accuracy=.8,predictions=[SECRET],timing=dict(scope='final_attempt',training_loop_seconds=12)))
        result=self.get('jobs/own-job/training');value=result.json['data']['training'];self.assertEqual(value['summaries'][0]['accuracy_percent']['value'],80)
        self.assertEqual(value['history']['status'],'NOT_INSTRUMENTED');self.assertNotIn(SECRET,result.get_data(as_text=True));self.assertIsNone(value['summaries'][0]['attempt'])
    def test_epoch_history_has_no_invented_clock_or_attempt_and_no_raw_logs(self):
        self.artifact('reference-epoch-log','tiny-cnn-epoch-v1',b'private text NEVER_EXPOSE\n[Worker 1] Epoch 1/2 | Loss: 0.4000 | Acc: 75.00%\n[Worker 1] Epoch 2/2 | Loss: 0.3000 | Acc: 80.00%\n',rank=1)
        result=self.get('jobs/own-job/training');value=result.json['data']['training']['history'];self.assertEqual(len(value['series'][0]['points']),2)
        self.assertIsNone(value['series'][0]['points'][0]['sampled_at']);self.assertEqual(value['attempt_status'],'NOT_INSTRUMENTED');self.assertNotIn('NEVER_EXPOSE',result.get_data(as_text=True))
    def test_epoch_reset_mixed_rank_and_unmapped_rank_rejected(self):
        for raw in (b'[Worker 1] Epoch 2/2 | Loss: 0.4 | Acc: 70.00%\n[Worker 1] Epoch 1/2 | Loss: 0.4 | Acc: 70.00%',b'[Worker 2] Epoch 1/2 | Loss: 0.4 | Acc: 70.00%'):
            with self.assertRaises(SourceUnavailable):TrainingArtifactAdapter.epochs(raw,1)
        self.artifact('reference-epoch-log','tiny-cnn-epoch-v1',b'[Worker 9] Epoch 1/2 | Loss: 0.4 | Acc: 70.00%',rank=9)
        self.assertEqual(self.get('jobs/own-job/training').json['data']['training']['issues'][0]['reason'],'RANK_MAPPING_UNAVAILABLE')
    def test_ddp_per_rank_final_throughput_and_missing_sync(self):
        self.artifact('example-summary','ddp-classification-v1',dict(job_id='own-job',rank=1,world_size=3,training_steps=40,samples_processed_per_rank=900,timing=dict(scope='final_attempt',training_loop_seconds=30)),rank=1)
        value=self.get('jobs/own-job/training').json['data']['training'];self.assertEqual(value['summaries'][0]['samples_per_second']['value'],30)
        self.assertEqual(value['summaries'][0]['samples_per_second']['scope'],'published_rank_final_loop');self.assertEqual(value['synchronization_seconds']['status'],'NOT_INSTRUMENTED')
    def test_recorded_timing_units_missing_values_and_no_recomputation(self):
        self.artifact('system-timing','job-timing-v1',dict(schema_version=1,job_id='own-job',units='seconds',full_training_wall_seconds=100,final_attempt_training_loop_seconds=None))
        values=self.get('jobs/own-job/training').json['data']['training']['timings'][0]['values']
        self.assertEqual(values['full_training_wall_seconds']['value'],100);self.assertEqual(values['final_attempt_training_loop_seconds']['status'],'NOT_INSTRUMENTED')
    def test_artifact_wrong_job_invalid_values_and_missing_file(self):
        self.artifact('example-summary','classification-v1',dict(job_id='other-job',final_loss=.4))
        value=self.get('jobs/own-job/training').json['data']['training'];self.assertEqual(value['issues'][0]['reason'],'ARTIFACT_JOB_MISMATCH')
        self.data['artifacts']=[];row=self.artifact('example-summary','classification-v1',dict(job_id='own-job',final_loss=-1,training_accuracy=1.2,training_steps=True))
        summary=self.get('jobs/own-job/training').json['data']['training']['summaries'][0];self.assertEqual(summary['final_loss']['status'],'INVALID_RECORD');self.assertIsNone(summary['accuracy_percent']['value']);self.assertIsNone(summary['training_steps']['value'])
        (self.source/row['path']).unlink();self.assertEqual(self.get('jobs/own-job/training').json['data']['training']['status'],'PARTIAL_RECORD')
    def test_cross_owner_artifacts_never_opened(self):
        self.artifact('example-summary','classification-v1',dict(job_id='other-job',private=SECRET),owner='bob',job_id='other-job')
        with patch('monitoring.application.sources.sealed_read',wraps=sealed_read) as read:
            self.assertEqual(self.get('jobs/other-job/training').status_code,404)
            self.assertFalse(any('artifact-' in str(call) for call in read.call_args_list))
    def test_default_disabled_and_unauthorized_before_any_source_read(self):
        closed=create_app({**self.values,'MONITORING_APPLICATION_SOURCES':''}).test_client()
        with patch('monitoring.application_api.Publication',side_effect=AssertionError('must not read')):
            self.assertEqual(self.get('jobs',client=closed).status_code,503)
            self.assertEqual(self.get('jobs',token='wrong').status_code,401)
            self.assertEqual(self.client.get('/api/monitoring/v1/live/application/jobs').status_code,401)
    def test_expired_grant_and_demo_identity_cannot_authorize(self):
        settings=self.app.config['MONITORING_SETTINGS'];self.app.config['MONITORING_SETTINGS']=replace(settings,application=replace(settings.application,grants=(OwnerGrant('alice',TOKEN,time.time()-1),)))
        self.assertEqual(self.get('jobs').status_code,401)
        demo=create_app({**self.values,'MONITORING_MODE':'demo','MONITORING_DATABASE':self.root/'demo.sqlite3','MONITORING_APPLICATION_SOURCES':'does-not-exist.json'}).test_client()
        self.assertEqual(self.get('jobs',client=demo).status_code,503)
    def test_demo_live_hybrid_separation(self):
        hybrid=create_app({**self.values,'MONITORING_MODE':'hybrid','MONITORING_DATABASE':self.root/'hybrid.sqlite3'}).test_client()
        value=self.get('jobs',client=hybrid);self.assertEqual(value.json['mode'],'hybrid');self.assertEqual(value.json['data']['origin'],'actual');self.assertNotIn('demo-job',value.get_data(as_text=True))
        self.assertEqual(self.client.get('/api/monitoring/v1/jobs').status_code,503)
        self.assertFalse(self.app.extensions['live_runtime'].enabled)
    def test_read_only_all_methods_and_source_files_unchanged(self):
        before={p.name:sha(p.read_bytes()) for p in self.source.iterdir()}
        for path in ('session','sources','datasets','jobs','jobs/own-job','jobs/own-job/checkpoints','jobs/own-job/recovery','jobs/own-job/scheduler','jobs/own-job/training'):
            self.assertEqual(self.get(path).status_code,200,path)
            for method in ('POST','PUT','PATCH','DELETE'):
                self.assertEqual(self.client.open('/api/monitoring/v1/live/application/'+path,method=method,headers={'Authorization':'Bearer '+TOKEN}).status_code,405)
        self.assertEqual(before,{p.name:sha(p.read_bytes()) for p in self.source.iterdir()})
        self.assertFalse(any(p.suffix in ('.wal','.shm','.journal') or p.name.endswith(('-wal','-shm','-journal')) for p in self.source.iterdir()))
    def test_sqlite_authorizer_denies_write_attach_pragma_and_unknown_table(self):
        for statement in ("UPDATE jobs SET status='FAILED'", "ATTACH DATABASE ':memory:' AS x",'PRAGMA journal_mode=WAL',"SELECT name FROM sqlite_master",'SELECT load_extension(\'x\')'):
            with self.subTest(statement=statement),self.assertRaises(SourceUnavailable):
                with self.pub().database('jobs') as db:db.db.execute(statement)
    def test_wal_image_hash_tampering_and_views_rejected(self):
        raw=bytearray((self.source/'jobs.sqlite3').read_bytes());raw[18:20]=b'\x02\x02';self.write_source('jobs',bytes(raw));self.publish();self.assertEqual(self.get('jobs').status_code,503)
        self.write_source('jobs',jobs_image());self.publish();(self.source/'jobs.sqlite3').write_bytes(b'tampered');self.assertEqual(self.get('jobs').status_code,503)
        self.write_source('jobs',jobs_image());self.mutate('jobs','CREATE VIEW dangerous AS SELECT * FROM jobs');self.assertEqual(self.get('jobs').status_code,503)
    def test_unsafe_paths_symlink_hardlink_and_changed_snapshot(self):
        for path in ('../jobs.sqlite3','/etc/passwd','a//b','./jobs.sqlite3'):
            with self.subTest(path=path),self.assertRaises(SourceUnavailable):sealed_read(self.source,path,100)
        (self.source/'linked').symlink_to(self.source/'jobs.sqlite3')
        with self.assertRaises(SourceUnavailable):sealed_read(self.source,'linked',1000000)
        os.link(self.source/'jobs.sqlite3',self.source/'hardlink')
        with self.assertRaises(SourceUnavailable):sealed_read(self.source,'hardlink',1000000)
    def test_invalid_json_duplicate_fields_and_bounded_sources(self):
        for data in (b'{"a":1,"a":2}',b'{"a":NaN}',b'['*2000):
            with self.assertRaises(SourceUnavailable):strict_json(data)
        self.data['published_at']=AT+100;self.publish();self.assertEqual(self.get('jobs').status_code,503)
    def test_grant_configuration_limits_scopes_and_repr(self):
        self.assertNotIn(TOKEN,repr(load_settings(self.values)))
        data=json.loads(self.profile.read_text())
        for change in (dict(root='../controller'),dict(authorization='demo-cookie'),dict(max_age_seconds=0),dict(grants=[dict(owner='../../bob',token_env='TEST_OWNER_ALICE',expires_at='2035-01-01T00:00:00Z')])):
            self.profile.write_text(json.dumps({**data,**change}))
            with self.subTest(change=change),self.assertRaises(ValueError):load_settings(self.values)
    def test_infrastructure_token_is_not_an_application_grant(self):
        profile=self.root/'nodes.json';profile.write_text(json.dumps(dict(schema_version=1,nodes=[],admin_token_env='TEST_INFRA')))
        with self.assertRaises(ValueError):load_settings({**self.values,'MONITORING_SOURCES':str(profile),'TEST_INFRA':TOKEN})
        app=create_app({**self.values,'MONITORING_SOURCES':str(profile),'TEST_INFRA':'infrastructure-'+'x'*40})
        self.assertEqual(self.get('jobs',token='infrastructure-'+'x'*40,client=app.test_client()).status_code,401)

    def test_zero_size_file_requires_verified_presence(self):
        db=sqlite3.connect(':memory:');db.deserialize((self.source/'registry.sqlite3').read_bytes())
        identity='ds_'+'c'*32;file=dict(path='empty.bin',type='file',sha256='c'*64,size_bytes=0)
        raw=canonical(dict(schema_version=1,kind='dataset-manifest',dataset_id=identity,version=1,owner='alice',previous_manifest_sha256=None,entries=[file]));digest=sha(raw)
        insert(db,'storage_datasets',dataset_id=identity,owner='alice',head_version=1)
        insert(db,'storage_dataset_versions',dataset_id=identity,version=1,manifest_sha256=digest)
        insert(db,'storage_manifests',sha256=digest,kind='dataset-manifest',canonical=raw)
        insert(db,'storage_manifest_entries',manifest_sha256=digest,path='empty.bin',type='file',artifact_sha256='c'*64,size_bytes=0)
        insert(db,'storage_artifacts',sha256='c'*64,size_bytes=0)
        insert(db,'cache_registry_entries',session_id='pi01-session',worker_id='pi01',cache_id='pi01-cache',cache_epoch=1,sha256='c'*64,size_bytes=0,state='VERIFIED',verified_bytes=0,inventory_sequence=2,last_verified_at_ns=NS,updated_at_ns=NS)
        db.commit();self.write_source('registry',db.serialize());db.close();self.publish()
        value=DatasetCacheAdapter(self.pub()).snapshot('alice',identity)['items'][0]
        self.assertEqual(value['required_bytes'],0);self.assertTrue(value['workers'][0]['complete']);self.assertFalse(value['workers'][1]['complete']);self.assertIsNone(value['workers'][0]['coverage_percent'])
    def test_revoked_cache_auth_and_wrong_verified_size_unknown(self):
        self.mutate('registry',"UPDATE cache_registry_workers SET auth_state='REVOKED' WHERE worker_id='pi01'")
        self.assertIsNone(self.coverage()['workers'][0]['cached_bytes'])
        self.mutate('registry',"UPDATE cache_registry_entries SET size_bytes=1,verified_bytes=1 WHERE worker_id='pi02'")
        self.assertIsNone(self.coverage()['workers'][1]['cached_bytes'])
    def test_missing_cache_schema_and_removed_member(self):
        self.mutate('registry',"UPDATE cache_registry_entries SET state='REMOVED',verified_bytes=0 WHERE worker_id='pi01' AND sha256=?",('b'*64,))
        self.assertEqual(self.coverage()['workers'][0]['cached_bytes'],500000000)
        self.mutate('registry','DROP TABLE cache_registry_sessions')
        self.assertTrue(all(w['inventory_status']=='REGISTRY_UNAVAILABLE' for w in self.coverage()['workers']))
    def test_artifact_staleness_and_nonfinite_or_huge_values(self):
        row=self.artifact('example-summary','classification-v1',dict(job_id='own-job',final_loss=10**350))
        summary=self.get('jobs/own-job/training').json['data']['training']['summaries'][0]
        self.assertEqual(summary['final_loss']['status'],'INVALID_RECORD')
        row['captured_at']=AT-31;self.publish()
        self.assertEqual(self.get('jobs/own-job/training').json['data']['training']['issues'][0]['status'],'STALE')
    def test_ownerless_original_cookie_does_not_authorize(self):
        self.client.set_cookie('session','original-website-session')
        self.client.set_cookie('monitoring_lab_demo','demo-admin')
        with patch('monitoring.application_api.Publication',side_effect=AssertionError('must not open')):
            self.assertEqual(self.client.get('/api/monitoring/v1/live/application/jobs').status_code,401)
    def test_real_loopback_startup_application_reads_live_and_hybrid(self):
        # Isolated representative records over real HTTP; not real deployment evidence.
        import socket
        import subprocess
        from urllib.request import build_opener,ProxyHandler,Request
        from urllib.error import HTTPError
        opener=build_opener(ProxyHandler({}))
        for mode in ('live','hybrid'):
            with socket.socket() as probe:probe.bind(('127.0.0.1',0));port=probe.getsockname()[1]
            env={**os.environ,**{k:str(v) for k,v in self.values.items() if k!='TESTING'},'MONITORING_MODE':mode,'MONITORING_PORT':str(port),'MONITORING_SOURCES':'','MONITORING_DATABASE':str(self.root/(mode+'-http.sqlite3')),'PYTHONDONTWRITEBYTECODE':'1'}
            with (self.root/(mode+'-http.log')).open('w+') as log:
                process=subprocess.Popen([str(ROOT/'start_monitoring.sh')],cwd=ROOT,env=env,stdout=log,stderr=log)
                try:
                    base='http://127.0.0.1:'+str(port);url=base+'/api/monitoring/v1/live/application/jobs'
                    deadline=time.monotonic()+8;payload=None
                    while time.monotonic()<deadline and process.poll() is None:
                        try:
                            with opener.open(Request(url,headers={'Authorization':'Bearer '+TOKEN}),timeout=.5) as response:payload=json.load(response)
                            break
                        except OSError:time.sleep(.05)
                    log.seek(0);self.assertIsNotNone(payload,log.read());self.assertEqual(payload['mode'],mode);self.assertEqual(payload['data']['origin'],'actual');self.assertEqual([j['job_id'] for j in payload['data']['items']],['own-job'])
                    with self.assertRaises(HTTPError) as error:opener.open(url,timeout=1)
                    self.assertEqual(error.exception.code,401)
                    with opener.open(base+'/jobs',timeout=2) as response:self.assertIn(b'<div id="root"></div>',response.read())
                finally:
                    if process.poll() is None:process.terminate();process.wait(timeout=5)


if __name__=='__main__':unittest.main()

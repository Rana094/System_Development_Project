"""Phase7 record/import/export/calculation/security/migration acceptance."""
from pathlib import Path
import csv
import hashlib
import io
import json
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'backend'))
from monitoring import create_app
from monitoring import experiments as m
from monitoring.database import CHECKSUM,MIGRATION,V2_CHECKSUM,schema_version,initialize_database
from monitoring.operations_schema import STATEMENTS,seed
from monitoring.operations_store import transaction
PREFIX='/api/monitoring/v1'


def record(**changes):
    return dict(run_key='run-1',name='Submitted run',dataset_id='images',dataset_version='sha256-v1',dataset_bytes=502000000,
                worker_count=3,cache_condition='cold',network_conditions='1Gbps loss0',scheduling_strategy='NFS Only',
                workload='cnn600 batch32',comparison_protocol='controlled-v1',recorded_at='2026-11-20T10:00:00Z',
                origin='user_reported',preparation_seconds=20,transfer_bytes=502000000,training_samples_per_second=100,
                execution_seconds=100,**{})|changes


class ExperimentMathTests(unittest.TestCase):
    def test_valid_record_nulls_and_units(self):
        r=m.validate(record(transfer_bytes=None));self.assertIsNone(r['transfer_bytes']);self.assertTrue(r['recorded_at'].endswith('Z'))
    def test_invalid_values_and_types(self):
        for key,value in [('dataset_bytes',True),('worker_count',4),('worker_count',1.2),('transfer_bytes',2.2),('execution_seconds',-1),('training_samples_per_second',float('nan')),('preparation_seconds',float('inf')),('origin','measured'),('origin','simulated'),('recorded_at','2026-11-20'),('run_key','a/b'),('name','bad\nvalue'),('scheduling_strategy','magic')]:
            with self.subTest(key=key,value=value),self.assertRaises(ValueError):m.validate(record(**{key:value}))
        with self.assertRaises(ValueError):m.validate(record(preparation_seconds=101))
        with self.assertRaises(ValueError):m.validate(record(extra='untrusted'))
    def test_percentage_directions_and_multi_run_mean_sd(self):
        rows=[record(run_key='a',execution_seconds=100),record(run_key='b',execution_seconds=120),record(run_key='c',scheduling_strategy='Hybrid Cache',execution_seconds=55,preparation_seconds=10,training_samples_per_second=150)]
        result=m.compare(rows);base,hybrid=result['groups'];self.assertTrue(result['valid'])
        self.assertEqual(base['metrics']['execution_seconds']['mean'],110)
        self.assertAlmostEqual(base['metrics']['execution_seconds']['sample_sd'],14.1421356237)
        self.assertEqual(hybrid['metrics']['execution_seconds']['improvement_percent'],50)
        self.assertEqual(hybrid['metrics']['training_samples_per_second']['improvement_percent'],50)
    def test_regression_negative_and_zero_baseline(self):
        rows=[record(transfer_bytes=0),record(run_key='b',scheduling_strategy='Hybrid Cache',execution_seconds=150)]
        group=m.compare(rows)['groups'][1]['metrics'];self.assertEqual(group['execution_seconds']['improvement_percent'],-50)
        self.assertIsNone(group['transfer_bytes']['improvement_percent']);self.assertIn('positive',group['transfer_bytes']['improvement_unavailable_reason'])
    def test_extreme_percentage_cannot_emit_nonfinite_json(self):
        value=m.compare([record(training_samples_per_second=5e-324),record(run_key='b',scheduling_strategy='Hybrid Cache',training_samples_per_second=9e15)])['groups'][1]['metrics']['training_samples_per_second']
        self.assertIsNone(value['improvement_percent']);self.assertIn('finite',value['improvement_unavailable_reason'])
        json.dumps(value,allow_nan=False)
    def test_missing_values_no_percentage_no_zero_fill(self):
        rows=[record(),record(run_key='b',execution_seconds=None),record(run_key='c',scheduling_strategy='Hybrid Cache')]
        result=m.compare(rows);self.assertEqual(result['groups'][0]['metrics']['execution_seconds']['n'],1)
        self.assertIsNone(result['groups'][1]['metrics']['execution_seconds']['improvement_percent'])
    def test_incompatible_cohorts_and_mixed_origins(self):
        for key,value in [('dataset_version','v2'),('dataset_bytes',10),('worker_count',1),('network_conditions','100Mbps'),('workload','other'),('comparison_protocol','other'),('origin','simulated')]:
            with self.subTest(key=key):
                result=m.compare([record(),record(run_key='b',scheduling_strategy='Hybrid Cache',**{key:value})]);self.assertFalse(result['valid']);self.assertIsNone(result['groups'][0]['metrics']['execution_seconds']['improvement_percent'])
    def test_cache_treatment_varies_between_not_within_groups(self):
        self.assertTrue(m.compare([record(),record(run_key='b',scheduling_strategy='Hybrid Cache',cache_condition='warm')])['valid'])
        self.assertFalse(m.compare([record(),record(run_key='b',cache_condition='warm')])['valid'])
    def test_missing_baseline_and_empty(self):
        self.assertFalse(m.compare([])['valid']);self.assertFalse(m.compare([record(scheduling_strategy='Hybrid Cache')])['valid'])
    def test_json_import_and_reject_duplicate_nonfinite_fields(self):
        self.assertEqual(m.parse_import(json.dumps({'records':[record()]}).encode(),'json')[0],m.validate(record()))
        for raw in [b'{"records":[],"records":[]}',b'{"records":[NaN]}',b'[]',b'{broken',b'\xff',b'['*1100+b']'*1100]:
            with self.subTest(raw=raw),self.assertRaises(ValueError):m.parse_import(raw,'json')
    def test_csv_roundtrip_nulls_unicode_and_formula_escape(self):
        value=record(name='=HYPERLINK("evil")',cache_condition="'warm",transfer_bytes=None)
        text=m.csv_text([value],m.FIELDS);self.assertIn("'=HYPERLINK",text)
        self.assertEqual(m.parse_import(text.encode(),'csv'),[m.validate(value)])
    def test_import_bounds_duplicate_headers_and_width(self):
        for raw,kind in [(b'x'*65537,'json'),(json.dumps({'records':[record()]*101}).encode(),'json'),(json.dumps({'records':[record(),record()]}).encode(),'json'),(b'a,a\n1,2','csv'),(m.csv_text([record()],m.FIELDS).encode()+b'a,b\n','csv')]:
            with self.subTest(kind=kind,size=len(raw)),self.assertRaises(ValueError):m.parse_import(raw,kind)


class ExperimentApiTests(unittest.TestCase):
    def setUp(self):
        (ROOT/'var/tests').mkdir(parents=True,exist_ok=True);self.tmp=tempfile.TemporaryDirectory(dir=ROOT/'var/tests');self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/'test.sqlite3';self.values={'TESTING':True,'MONITORING_DATABASE':self.path}
        self.app=create_app(self.values);self.client=self.app.test_client();self.csrf=None;self.login()
    def login(self,identity=None):
        data=self.client.get(PREFIX+'/auth/session').json['data']
        if identity:data=self.client.post(PREFIX+'/auth/login',json={'identity':identity},headers={'X-CSRF-Token':data['csrf']}).json['data']
        self.csrf=data['csrf']
    def post(self,path='/experiments',value=None):return self.client.post(PREFIX+path,json=value or record(),headers={'X-CSRF-Token':self.csrf})
    def test_create_persist_reopen_and_owner_scopes(self):
        self.assertEqual(self.post().status_code,200)
        data=self.client.get(PREFIX+'/experiments?origin=user_reported').json['data'];self.assertEqual(len(data['items']),1);self.assertEqual(data['items'][0]['origin'],'user_reported')
        self.login('demo-peer');self.assertEqual(self.client.get(PREFIX+'/experiments?origin=user_reported').json['data']['items'],[])
        self.assertEqual(self.client.get(PREFIX+'/experiments/export?origin=user_reported').json['records'],[])
        self.login('demo-admin');self.assertEqual(len(self.client.get(PREFIX+'/experiments?origin=user_reported').json['data']['items']),1)
        reopened=create_app(self.values);self.assertEqual(schema_version(reopened.config['MONITORING_SETTINGS']),3)
    def test_seed_is_deterministic_and_separate(self):
        data=self.client.get(PREFIX+'/experiments').json['data'];self.assertEqual(len(data['items']),12);self.assertTrue(data['comparison']['valid']);self.assertTrue(all(g['runs']==3 for g in data['comparison']['groups']))
        self.assertEqual(self.client.get(PREFIX+'/experiments?origin=user_reported').json['data']['items'],[])
    def test_auth_csrf_and_live_denied_before_database(self):
        fresh=self.app.test_client();self.assertEqual(fresh.get(PREFIX+'/experiments').status_code,401)
        self.assertEqual(self.client.post(PREFIX+'/experiments',json=record()).status_code,403)
        live=create_app({**self.values,'MONITORING_MODE':'live','MONITORING_DATABASE':Path(self.tmp.name)/'live.sqlite3'})
        with patch('monitoring.operations_store.sqlite3.connect',side_effect=AssertionError('No DB access')):
            for path in ('/experiments','/experiments/export','/reports','/reports/cluster','/reports/jobs/export'):
                self.assertEqual(live.test_client().get(PREFIX+path).status_code,503)
            self.assertEqual(live.test_client().post(PREFIX+'/experiments',json=record()).status_code,503)
            self.assertEqual(live.test_client().post(PREFIX+'/admin/recovery/demo-actions',json={}).status_code,403)
    def test_atomic_import_and_duplicate_existing(self):
        self.post();raw=json.dumps({'records':[record(run_key='new'),record()]})
        response=self.client.post(PREFIX+'/experiments/import',data=raw,content_type='application/json',headers={'X-CSRF-Token':self.csrf});self.assertEqual(response.status_code,409)
        rows=self.client.get(PREFIX+'/experiments?origin=user_reported').json['data']['items'];self.assertEqual([r['run_key'] for r in rows],['run-1'])
    def test_valid_csv_import_json_export_and_csv_injection_safety(self):
        value=record(name='=1+1');raw=m.csv_text([value],m.FIELDS)
        self.assertEqual(self.client.post(PREFIX+'/experiments/import',data=raw,content_type='text/csv',headers={'X-CSRF-Token':self.csrf}).status_code,200)
        response=self.client.get(PREFIX+'/experiments/export?origin=user_reported&format=csv');self.assertIn('attachment;',response.headers['Content-Disposition']);self.assertIn("'=1+1",response.text)
        self.assertEqual(m.parse_import(response.data,'csv'),[m.validate(value)])
        self.assertEqual(self.client.get(PREFIX+'/experiments/export?origin=user_reported').json['records'],[m.validate(value)])
    def test_invalid_import_is_atomic_and_size_limit(self):
        for body in ({'records':[record(),record(run_key='b',worker_count=0)]},{'records':[]}):
            self.assertEqual(self.post('/experiments/import',body).status_code,400)
        self.assertEqual(self.client.post(PREFIX+'/experiments/import',data=b'x'*65537,content_type='text/csv',headers={'X-CSRF-Token':self.csrf}).status_code,413)
        self.assertEqual(self.client.get(PREFIX+'/experiments?origin=user_reported').json['data']['items'],[])
    def test_cohort_filter_and_unknown_query(self):
        self.post();self.post(value=record(run_key='second',worker_count=1))
        data=self.client.get(PREFIX+'/experiments?origin=user_reported').json['data'];self.assertEqual(len(data['cohorts']),2);self.assertFalse(data['comparison']['valid'])
        scoped=self.client.get(PREFIX+'/experiments?origin=user_reported&cohort='+data['cohorts'][0]['id']).json['data'];self.assertEqual(len(scoped['items']),1);self.assertTrue(scoped['comparison']['valid'])
        for query in ('origin=actual','format=xml','cohort=wrong','baseline=magic','url=http://pi01'):
            self.assertEqual(self.client.get(PREFIX+'/experiments?'+query).status_code,400)
    def test_catalog_student_and_admin_reports(self):
        self.assertEqual([r['id'] for r in self.client.get(PREFIX+'/reports').json['data']['items']],['jobs','experiments'])
        for kind in ('cluster','nfs','cache','recovery','alerts'):self.assertEqual(self.client.get(PREFIX+'/reports/'+kind).status_code,403)
        report=self.client.get(PREFIX+'/reports/jobs').json['data'];self.assertTrue(all(r['entity'] in ('demo-job-101','demo-job-103','demo-job-105') for r in report['rows']))
        self.login('demo-admin');self.assertEqual(len(self.client.get(PREFIX+'/reports').json['data']['items']),7)
    def test_seven_reports_exports_simulation_units_and_read_only(self):
        self.login('demo-admin');before=self.path.read_bytes()
        with patch('socket.socket.connect',side_effect=AssertionError('No network')):
            for kind in ('cluster','nfs','cache','jobs','recovery','experiments','alerts'):
                report=self.client.get(PREFIX+'/reports/'+kind).json['data'];self.assertIn('SIMULATED',report['watermark'])
                for fmt in ('csv','json'):
                    r=self.client.get(PREFIX+f'/reports/{kind}/export?format={fmt}&snapshot_at='+report['snapshot_at']);self.assertEqual(r.status_code,200);self.assertIn('SIMULATED',r.text)
                    if fmt=='json':self.assertEqual(r.json['rows'],report['rows'])
        self.assertEqual(before,self.path.read_bytes())
    def test_missing_metrics_retained_cache_layers_not_added(self):
        self.login('demo-admin');rows=self.client.get(PREFIX+'/reports/jobs').json['data']['rows'];self.assertTrue(any(r['entity']=='demo-job-102' and r['metric']=='job.training.samples_rate' and r['value'] is None for r in rows))
        rows=self.client.get(PREFIX+'/reports/cache').json['data']['rows'];self.assertEqual(next(r['value'] for r in rows if r['entity']=='pi01' and r['metric']=='used_bytes'),506000000)
        self.assertTrue(any(r['source_id']=='demo-fscache-v1' and r['metric']=='hit_ratio_percent' and r['value'] is None for r in rows))
    def test_empty_alert_report_and_persisted_alert_projection(self):
        self.login('demo-admin');self.assertEqual(self.client.get(PREFIX+'/reports/alerts').json['data']['rows'],[])
        self.assertEqual(self.post('/admin/alerts/demo-evaluate',{'scenario':'warning','steps':3}).status_code,200)
        rows=self.client.get(PREFIX+'/reports/alerts').json['data']['rows'];self.assertTrue(any(r['metric']=='active.warning' for r in rows))
    def test_export_unverified_origin_and_invalid_formats(self):
        self.post();response=self.client.get(PREFIX+'/reports/experiments/export?origin=user_reported');self.assertIn('SIMULATED',response.json['watermark']);self.assertEqual({r['origin'] for r in response.json['rows']},{'user_reported'})
        for path in ('/reports/cluster/export?format=pdf','/experiments/export?format=pdf'):
            self.login('demo-admin');self.assertEqual(self.client.get(PREFIX+path).status_code,400)
    def test_v1_and_v2_upgrade_preserve_existing_data_and_idempotence(self):
        for version in (1,2):
            path=Path(self.tmp.name)/f'old{version}.sqlite3'
            with sqlite3.connect(path) as db:
                db.execute('CREATE TABLE schema_migrations(version INTEGER PRIMARY KEY,checksum TEXT NOT NULL,applied_at TEXT)');db.execute(MIGRATION);db.execute('INSERT INTO app_metadata VALUES (?,?)',('mode','demo'));db.execute('INSERT INTO schema_migrations VALUES (1,?,NULL)',(CHECKSUM,))
                if version==2:
                    for statement in STATEMENTS:db.execute(statement)
                    seed(db,'demo');db.execute('UPDATE alert_rules SET warning=81 WHERE id="cpu"');db.execute('INSERT INTO schema_migrations VALUES (2,?,NULL)',(V2_CHECKSUM,))
            app=create_app({**self.values,'MONITORING_DATABASE':path});settings=app.config['MONITORING_SETTINGS'];self.assertEqual(schema_version(settings),3)
            if version==2:
                with sqlite3.connect(path) as db:self.assertEqual(db.execute('SELECT warning FROM alert_rules WHERE id="cpu"').fetchone()[0],81)
            before=path.read_bytes();initialize_database(settings);self.assertEqual(before,path.read_bytes())
    def test_templates_have_no_fabricated_results(self):
        for kind in ('csv','json'):
            rows=m.parse_import((ROOT/f'examples/experiment-template.{kind}').read_bytes(),kind)
            self.assertTrue(all(rows[0][name] is None for name in m.METRICS))
    def test_migration_failure_rolls_back_to_v2(self):
        from monitoring import database
        path=Path(self.tmp.name)/'rollback.sqlite3'
        with sqlite3.connect(path) as db:
            db.execute('CREATE TABLE schema_migrations(version INTEGER PRIMARY KEY,checksum TEXT NOT NULL,applied_at TEXT)');db.execute(MIGRATION)
            db.execute('INSERT INTO app_metadata VALUES (?,?)',('mode','demo'));db.execute('INSERT INTO schema_migrations VALUES (1,?,NULL)',(CHECKSUM,))
            for statement in STATEMENTS:db.execute(statement)
            seed(db,'demo');db.execute('INSERT INTO schema_migrations VALUES (2,?,NULL)',(V2_CHECKSUM,))
        before=path.read_bytes()
        with patch.object(database,'seed_experiments',side_effect=RuntimeError('injected migration failure')):
            with self.assertRaises(RuntimeError):create_app({**self.values,'MONITORING_DATABASE':path})
        self.assertEqual(before,path.read_bytes())
    def test_unknown_schema_and_checksum_refused_without_repair(self):
        with sqlite3.connect(self.path) as db:db.execute('CREATE TABLE unexpected (id TEXT)')
        before=self.path.read_bytes()
        with self.assertRaises(ValueError):initialize_database(self.app.config['MONITORING_SETTINGS'])
        self.assertEqual(before,self.path.read_bytes())


if __name__=='__main__':unittest.main()

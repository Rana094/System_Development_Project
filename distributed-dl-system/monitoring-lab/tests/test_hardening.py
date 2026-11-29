"""Phase10 final acceptance. Monitoring-owned fixtures; no Pis/original modules/DBs."""
from dataclasses import replace
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import time
import unittest
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'backend'));sys.path.insert(0,str(ROOT))
from monitoring import create_app
from monitoring.config import load_settings
from monitoring.operations_store import transaction
from monitoring import alert_engine as engine
from monitoring.live_config import LiveConfig,NodeSource,token
from monitoring.live_runtime import LiveRuntime
from monitoring.live_transport import SourceError
from sidecar.serve import main as sidecar_main

PREFIX='/api/monitoring/v1'
ORIGINAL=['/','/nodes','/jobs','/scheduler','/checkpoints','/recovery','/cache','/nfs','/power','/settings']
EXTRA=['/experiments','/reports','/live']

class HardeningTests(unittest.TestCase):
    def setUp(self):
        (ROOT/'var/tests').mkdir(parents=True,exist_ok=True)
        self.temp=tempfile.TemporaryDirectory(dir=ROOT/'var/tests');self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name)
        self.values={'TESTING':True,'MONITORING_MODE':'demo','MONITORING_DATABASE':self.root/'demo.sqlite3','MONITORING_SOURCES':'','MONITORING_APPLICATION_SOURCES':''}
        self.app=create_app(self.values);self.settings=self.app.config['MONITORING_SETTINGS'];self.client=self.app.test_client()
        self.csrf=self.client.get(PREFIX+'/auth/session').json['data']['csrf']
    def admin(self):
        result=self.client.post(PREFIX+'/auth/login',json={'identity':'demo-admin'},headers={'X-CSRF-Token':self.csrf})
        self.assertEqual(result.status_code,200);self.csrf=result.json['data']['csrf']
    def post(self,path,body):return self.client.post(PREFIX+path,json=body,headers={'X-CSRF-Token':self.csrf})
    def obs(self,at,value,**kwargs):
        return engine.Observation('node.cpu.utilization','test-node','pi01','sample-'+str(at),at,kwargs.pop('observed_at',at),value,'percent',**kwargs)
    def evaluate(self,at,value,**kwargs):
        with transaction(self.settings) as db:return engine.evaluate(db,self.obs(at,value,**kwargs))
    def active(self):
        with transaction(self.settings,readonly=True) as db:return [dict(row) for row in db.execute("SELECT * FROM alerts WHERE status='active'")]
    def warning(self):
        for at in (100,110,120):self.evaluate(at,85)
    def test_original_ten_and_three_added_spa_routes(self):
        for path in ORIGINAL+EXTRA+['/nodes/pi03','/jobs/demo-job-101','/cache/datasets/demo-502']:
            result=self.client.get(path);self.assertEqual(result.status_code,200,path);self.assertIn(b'<div id="root"></div>',result.data);result.close()
    def test_demo_factory_never_contacts_collectors(self):
        with patch('monitoring.live_transport.get_json',side_effect=AssertionError('offline demo')):
            self.assertFalse(self.app.extensions['live_runtime'].enabled)
            self.assertEqual(self.client.get(PREFIX+'/overview').status_code,200)
    def test_all_available_json_response_envelopes_and_errors(self):
        self.admin()
        paths=['/health','/capabilities','/overview','/nodes/pi03','/jobs/demo-job-101','/jobs/demo-job-101/history','/admin/scheduler/decisions','/admin/nfs?scenario=counter_reset','/admin/cache?scenario=missing_metadata','/admin/recovery','/admin/alerts','/admin/alerts/rules','/admin/alerts/history','/experiments','/reports','/reports/alerts']
        for path in paths:
            result=self.client.get(PREFIX+path);data=result.json;self.assertEqual(result.status_code,200,path)
            self.assertEqual(data['api_version'],'1');self.assertEqual(data['mode'],'demo');self.assertIn('data',data);self.assertIsInstance(data['meta']['partial'],bool);self.assertEqual(len(data['request_id']),32)
            self.assertEqual(result.headers['Cache-Control'],'no-store');self.assertNotIn('Access-Control-Allow-Origin',result.headers)
        for path in ('/unknown','/jobs/not-owned','/admin/alerts?limit=999','/admin/nfs?scenario=bad'):
            result=self.client.get(PREFIX+path);self.assertIn('error',result.json);self.assertNotIn('data',result.json)
    def test_host_allowlist_rejects_dns_rebinding_and_public_host(self):
        for host in ('evil.example','192.0.2.44','localhost.evil.example'):
            result=self.client.get(PREFIX+'/health',headers={'Host':host});self.assertEqual(result.status_code,400);self.assertEqual(result.json['error']['code'],'BAD_REQUEST')
        for host in ('localhost:8091','127.0.0.1:8091','[::1]:8091'):
            self.assertEqual(self.client.get(PREFIX+'/health',headers={'Host':host}).status_code,200)
    def test_cors_frames_forwarded_headers_and_secret_paths(self):
        response=self.client.get(PREFIX+'/health',headers={'Origin':'https://evil.example','X-Forwarded-Host':'evil.example'})
        self.assertNotIn('Access-Control-Allow-Origin',response.headers);self.assertIn("frame-ancestors 'none'",response.headers['Content-Security-Policy'])
        for path in ('/.env','/.git/config','/backend/monitoring/config.py','/var/demo/monitoring.sqlite3','/assets/../../.env'):
            result=self.client.get(path);self.assertEqual(result.status_code,404,path);self.assertNotIn('SECRET_KEY',result.get_data(as_text=True))
    def test_nonascii_csrf_rejected_without_500(self):
        result=self.client.post(PREFIX+'/auth/login',json={'identity':'demo-admin'},headers={'X-CSRF-Token':'\u00e9'*24})
        self.assertEqual(result.status_code,403)
    def test_public_bind_and_nonvisible_tokens_rejected(self):
        for bind in ('0.0.0.0','::','192.0.2.4'):
            with self.assertRaises(ValueError):load_settings({**self.values,'MONITORING_BIND':bind})
        for value in ('x'*32+'\x00','x'*32+'\x1b','x'*32+'\x7f'):
            with self.assertRaises(ValueError):token(value)
    def test_sidecar_wildcard_bind_refused_before_sampling(self):
        for bind in ('0.0.0.0','::','224.0.0.1'):
            with patch.object(sys,'argv',['serve.py','--node-id','fixture-node','--bind',bind,'--once']),patch('sidecar.serve.LinuxSampler',side_effect=AssertionError('must not sample')),self.assertRaises(SystemExit):sidecar_main()
    def test_read_transactions_do_not_reserve_write_lock(self):
        with transaction(self.settings,readonly=True) as reader:
            # BEGIN has not reserved a write lock. Another connection can reserve one.
            other=sqlite3.connect(self.settings.database,timeout=.01)
            try:other.execute('BEGIN IMMEDIATE');other.rollback()
            finally:other.close()
            reader.execute('SELECT COUNT(*) FROM alerts').fetchone()
            with self.assertRaises(sqlite3.OperationalError):reader.execute("UPDATE alert_rules SET warning=1")
    def test_read_endpoints_use_query_only(self):
        self.admin()
        from contextlib import contextmanager
        from monitoring.operations_store import transaction as original
        calls=[]
        @contextmanager
        def checked(*args,**kwargs):
            calls.append(kwargs.get('readonly'));self.assertTrue(kwargs.get('readonly'))
            with original(*args,**kwargs) as db:yield db
        with patch('monitoring.operations_api.transaction',checked),patch('monitoring.experiment_api.transaction',checked):
            for path in ('/admin/recovery','/admin/alerts','/admin/alerts/rules','/admin/alerts/history','/experiments','/experiments/export','/reports/alerts','/reports/alerts/export'):
                self.assertEqual(self.client.get(PREFIX+path).status_code,200,path)
        self.assertEqual(len(calls),8)
    def test_live_unavailable_nodes_backoff_and_no_demo_fallback(self):
        now=[100.];calls=[]
        def failed(*args,**kwargs):calls.append(args);raise SourceError('source_unreachable')
        runtime=LiveRuntime(LiveConfig(nodes=tuple(NodeSource(n,agent_url='http://127.0.0.1:1',read_resources=True) for n in ('pi01','pi02','pi03'))),transport=failed,clock=lambda:now[0],monotonic=lambda:now[0])
        runtime.poll_once();value=runtime.overview();self.assertEqual(value['configured_workers'],3);self.assertEqual(value['primary_fresh_workers'],0);self.assertIsNone(value['cpu']['value']);self.assertEqual(len(calls),6)
        with patch('monitoring.live_runtime.ThreadPoolExecutor',side_effect=AssertionError('all sources waiting')):runtime.poll_once()
        now[0]+=10;runtime.poll_once();self.assertEqual(len(calls),12)
        self.assertEqual(runtime.node('pi01')['sources']['agent_health']['consecutive_failures'],2)
        self.assertEqual(runtime.node('pi01')['sources']['agent_health']['next_poll_in_seconds'],20)
    def test_alert_warning_duration_and_duplicate_old_sample(self):
        self.evaluate(100,85);self.evaluate(110,85);self.assertEqual(self.active(),[]);self.evaluate(120,85)
        self.assertEqual(len(self.active()),1);self.assertEqual(self.active()[0]['severity'],'warning')
        self.assertEqual(self.evaluate(120,99),'ignored_duplicate_or_old');self.evaluate(130,85)
        self.assertEqual(len(self.active()),1);self.assertEqual(self.active()[0]['sample_count'],2)
    def test_alert_critical_escalation_ack_reset_and_hysteresis(self):
        self.warning()
        with transaction(self.settings) as db:self.assertEqual(engine.acknowledge(db,self.active()[0]['id'],'demo-admin',121),'acknowledged')
        for at in (130,140,150):self.evaluate(at,98)
        alert=self.active()[0];self.assertEqual(alert['severity'],'critical');self.assertIsNone(alert['acknowledged_at'])
        for at in (160,170,180):self.evaluate(at,91)
        self.assertEqual(self.active()[0]['severity'],'critical')
        for at in (190,200,210):self.evaluate(at,84)
        self.assertEqual(self.active()[0]['severity'],'warning')
    def test_alert_resolution_duration_and_new_instance(self):
        self.warning()
        self.evaluate(130,70);self.evaluate(140,70);self.assertEqual(len(self.active()),1);self.evaluate(150,70);self.assertEqual(self.active(),[])
        for at in (160,170,180):self.evaluate(at,85)
        with transaction(self.settings,readonly=True) as db:self.assertEqual(db.execute('SELECT COUNT(*) FROM alerts').fetchone()[0],2)
    def test_alert_missing_stale_gap_epoch_break_duration_not_resolve(self):
        self.evaluate(100,85);self.evaluate(110,None);self.evaluate(120,85);self.evaluate(130,85);self.assertEqual(self.active(),[])
        self.evaluate(140,85);self.assertEqual(len(self.active()),1)
        self.evaluate(150,0,observed_at=100);self.evaluate(160,None);self.assertEqual(len(self.active()),1)
        with transaction(self.settings) as db:
            db.execute('DELETE FROM alert_events');db.execute('DELETE FROM alert_states');db.execute('DELETE FROM alerts')
        self.evaluate(200,85);self.evaluate(230,85);self.evaluate(240,85,epoch='new-epoch');self.evaluate(250,85,epoch='new-epoch');self.assertEqual(self.active(),[])
    def test_alert_config_revision_ack_idempotency_and_persistence(self):
        self.warning();identity=self.active()[0]['id']
        with transaction(self.settings) as db:
            self.assertEqual(engine.acknowledge(db,identity,'demo-admin',125),'acknowledged');self.assertEqual(engine.acknowledge(db,identity,'demo-admin',126),'unchanged')
            rule=db.execute("SELECT * FROM alert_rules WHERE id='cpu'").fetchone()
            data={key:bool(rule[key]) if key=='enabled' else rule[key] for key in ('revision','warning','critical','hysteresis','duration_seconds','resolve_seconds','enabled')};data['warning']=81
            self.assertEqual(engine.update_rule(db,'cpu',data,'demo-admin',130),'updated');self.assertEqual(engine.update_rule(db,'cpu',data,'demo-admin',131),'conflict')
        reopened=create_app(self.values)
        with transaction(reopened.config['MONITORING_SETTINGS'],readonly=True) as db:
            self.assertEqual(db.execute("SELECT revision FROM alert_rules WHERE id='cpu'").fetchone()[0],2)
            self.assertEqual(db.execute('SELECT resolution_reason FROM alerts WHERE id=?',(identity,)).fetchone()[0],'configuration_changed')
    def test_all_eight_demo_alerts_offline_events_and_filters(self):
        self.admin()
        for scenario in ('healthy','critical','worker_offline','nfs_unavailable','collector_failure'):
            self.assertEqual(self.post('/admin/alerts/demo-evaluate',{'scenario':scenario,'steps':3}).status_code,200)
        value=self.client.get(PREFIX+'/admin/alerts').json['data'];self.assertGreater(value['counts']['active'],0)
        with transaction(self.settings,readonly=True) as db:
            self.assertEqual({r[0] for r in db.execute('SELECT DISTINCT rule_id FROM alerts')},{'cpu','ram','temperature','disk','worker_offline','nfs_unavailable','collector_failure','cache'})
        response=self.client.get(PREFIX+'/admin/alerts?rule_id=worker_offline&status=active').json['data'];self.assertEqual(len(response['items']),1)
        self.assertTrue(any(e['kind']=='worker_offline_detected' for e in self.client.get(PREFIX+'/admin/recovery').json['data']['events']))
    def test_demo_recovery_idempotent_and_no_actual_power(self):
        self.admin();body={'node_id':'pi03','action':'simulate_recovery','request_id':'phase10-idempotent','expected_mode':'demo'}
        first=self.post('/admin/recovery/demo-actions',body);self.assertEqual(first.status_code,200);self.assertFalse(first.json['data']['external_command_sent'])
        self.assertEqual(self.post('/admin/recovery/demo-actions',body).json['data'],first.json['data'])
        self.assertTrue(all(n['electrical_power_state']=='unknown' for n in self.client.get(PREFIX+'/admin/recovery').json['data']['nodes']))
    def test_live_hybrid_controls_denied_before_db_or_transports(self):
        for mode in ('live','hybrid'):
            client=create_app({**self.values,'MONITORING_MODE':mode,'MONITORING_DATABASE':self.root/(mode+'.sqlite3')}).test_client()
            with patch('monitoring.operations_api.transaction',side_effect=AssertionError('must not touch DB')):
                self.assertEqual(client.post(PREFIX+'/admin/recovery/demo-actions',json={}).status_code,403)
                self.assertEqual(client.post(PREFIX+'/admin/alerts/demo-evaluate',json={}).status_code,503)
    def test_admin_csrf_authorization_and_command_injection(self):
        self.assertEqual(self.client.get(PREFIX+'/admin/alerts').status_code,403);self.admin()
        self.assertEqual(self.client.post(PREFIX+'/admin/alerts/demo-evaluate',json={'scenario':'critical','steps':3}).status_code,403)
        for body in ({'node_id':'pi01; touch /tmp/pwn','action':'simulate_recovery','request_id':'hardening-test','expected_mode':'demo'},{'node_id':'pi01','action':'reboot','request_id':'hardening-test','expected_mode':'demo'}):
            self.assertEqual(self.post('/admin/recovery/demo-actions',body).status_code,400)
    def test_huge_threshold_invalid_observation_is_validation_not_500(self):
        self.admin();rule=self.client.get(PREFIX+'/admin/alerts/rules').json['data']['items'][0]
        values={key:rule[key] for key in ('revision','warning','critical','hysteresis','duration_seconds','resolve_seconds','enabled')};values['warning']=10**350
        response=self.client.put(PREFIX+'/admin/alerts/rules/'+rule['id'],json=values,headers={'X-CSRF-Token':self.csrf})
        self.assertEqual(response.status_code,400)
        with self.assertRaises(ValueError):self.obs(100,10**350)
    def test_capabilities_disclose_partial_readiness(self):
        data=self.client.get(PREFIX+'/capabilities').json['data'];self.assertEqual(data['phase'],10)
        for key in ('persistent_live_history','integration_enabled'):self.assertFalse(data['features'][key])
        for key in ('alert_ui','recovery_ui'):self.assertTrue(data['features'][key])
    def test_bounded_demo_history_compression_preserves_schema_and_gaps(self):
        import gzip
        from datetime import datetime,timezone,timedelta
        from urllib.parse import urlencode
        self.admin();end=datetime.now(timezone.utc)-timedelta(seconds=1)
        query=urlencode({'from':(end-timedelta(hours=1)).isoformat(),'to':end.isoformat(),'step_seconds':30,'scenario':'counter_reset','mount_id':'pi01-scratch'})
        path=PREFIX+'/admin/nfs/history?'+query
        plain=self.client.get(path);compressed=self.client.get(path,headers={'Accept-Encoding':'gzip'})
        self.assertEqual(compressed.headers['Content-Encoding'],'gzip');self.assertIn('Accept-Encoding',compressed.headers['Vary'])
        decoded=json.loads(gzip.decompress(compressed.data));self.assertEqual(decoded['data'],plain.json['data']);self.assertLess(len(compressed.data),len(plain.data)/4)
        self.assertTrue(any(p['value'] is None for s in decoded['data']['series'] for p in s['items']))
        self.assertNotIn('Content-Encoding',self.client.get(path,headers={'Accept-Encoding':'gzip;q=0'}).headers)
        self.assertNotIn('Content-Encoding',self.client.get(PREFIX+'/auth/session',headers={'Accept-Encoding':'gzip'}).headers)
    def test_consistent_monitoring_backup_persists_alert_history_without_overwrite(self):
        import importlib.util
        spec=importlib.util.spec_from_file_location('phase10_backup',ROOT/'scripts/backup_monitoring.py');module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        self.warning();before=self.settings.database.read_bytes();target=self.root/'backup.sqlite3'
        result=module.backup(self.settings.database,target);self.assertEqual(result['status'],'COMPLETE_VERIFIED');self.assertEqual(before,self.settings.database.read_bytes())
        with sqlite3.connect(target) as db:self.assertEqual(db.execute('SELECT COUNT(*) FROM alerts').fetchone()[0],1)
        self.assertEqual(target.stat().st_mode&0o777,0o600)
        with self.assertRaises(FileExistsError):module.backup(self.settings.database,target)
        with self.assertRaises(ValueError):module.backup(ROOT.parent/'controller/jobs.db',self.root/'unsafe.sqlite3')
    def test_reports_exports_provenance_and_no_state_writes(self):
        self.admin();before=self.settings.database.read_bytes()
        for kind in ('cluster','nfs','cache','jobs','recovery','experiments','alerts'):
            for fmt in ('json','csv'):
                response=self.client.get(PREFIX+'/reports/'+kind+'/export?format='+fmt);self.assertEqual(response.status_code,200)
                self.assertIn(b'SIMULATED',response.data);self.assertIn('attachment',response.headers['Content-Disposition']);self.assertNotIn('Set-Cookie',response.headers)
        self.assertEqual(before,self.settings.database.read_bytes())

if __name__=='__main__':unittest.main()

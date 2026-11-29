"""Phase6 completion: demo operations API, persistence, catalogs and safety."""
from contextlib import ExitStack
from pathlib import Path
import json
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'backend'))
from monitoring import create_app
from monitoring.operations_store import transaction
PREFIX='/api/monitoring/v1'

class OperationsTests(unittest.TestCase):
    def setUp(self):
        (ROOT/'var/tests').mkdir(parents=True,exist_ok=True)
        self.temp=tempfile.TemporaryDirectory(dir=ROOT/'var/tests');self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name)
        self.values={'TESTING':True,'MONITORING_MODE':'demo','MONITORING_DATABASE':self.root/'operations.sqlite3','MONITORING_SOURCES':'','MONITORING_APPLICATION_SOURCES':''}
        self.app=create_app(self.values);self.client=self.app.test_client();self.csrf=self.client.get(PREFIX+'/auth/session').json['data']['csrf'];self.login('demo-admin')
    def login(self,name):
        result=self.client.post(PREFIX+'/auth/login',json={'identity':name},headers={'X-CSRF-Token':self.csrf});self.assertEqual(result.status_code,200);self.csrf=result.json['data']['csrf']
    def post(self,path,body):return self.client.post(PREFIX+path,json=body,headers={'X-CSRF-Token':self.csrf})
    def evaluate(self,scenario='warning',steps=3):
        result=self.post('/admin/alerts/demo-evaluate',{'scenario':scenario,'steps':steps});self.assertEqual(result.status_code,200);return result.json['data']
    def get(self,path):return self.client.get(PREFIX+path)
    def test_catalog_has_all_rules_and_backend_scenarios(self):
        data=self.get('/admin/alerts/rules').json['data'];self.assertEqual(len(data['items']),8)
        self.assertEqual({r['id'] for r in data['items']},{'cpu','ram','temperature','disk','worker_offline','nfs_unavailable','collector_failure','cache'})
        self.assertEqual(data['step_seconds'],10);self.assertEqual(data['max_steps'],31);self.assertIn('missing',data['scenarios']);self.assertIn('stale',data['scenarios']);self.assertFalse(data['live_sources_available'])
    def test_initial_recovery_is_read_only_and_reports_separate_signals(self):
        before=self.app.config['MONITORING_SETTINGS'].database.read_bytes();data=self.get('/admin/recovery').json['data']
        self.assertEqual(before,self.app.config['MONITORING_SETTINGS'].database.read_bytes());self.assertEqual(len(data['nodes']),3);self.assertIsNone(data['clock']['simulated_at'])
        self.assertEqual(data['controls']['actions'],['simulate_power_on','simulate_power_off','simulate_recovery']);self.assertEqual(data['counts'],{'events':0,'attempts':0})
        for node in data['nodes']:self.assertEqual(node['electrical_power_state'],'unknown');self.assertFalse(node['actual_esp32_connection_available'])
        self.assertIsNone(data['nodes'][1]['esp32_status'])
    def test_simulated_power_does_not_change_heartbeat_or_electrical_state(self):
        before=self.get('/admin/recovery').json['data']['nodes'][2]
        for action,power in (('simulate_power_on','on'),('simulate_power_off','off')):
            body={'node_id':'pi03','action':action,'request_id':'test-request-'+action,'expected_mode':'demo'}
            result=self.post('/admin/recovery/demo-actions',body);self.assertEqual(result.status_code,200);self.assertFalse(result.json['data']['external_command_sent'])
            after=self.get('/admin/recovery').json['data']['nodes'][2];self.assertEqual(after['simulated_power_state'],power);self.assertEqual(after['connectivity'],before['connectivity']);self.assertEqual(after['agent_health'],before['agent_health']);self.assertEqual(after['electrical_power_state'],'unknown')
    def test_recovery_attempt_checkpoint_and_migration_are_distinct_records(self):
        body={'node_id':'pi03','action':'simulate_recovery','request_id':'recovery-distinct','expected_mode':'demo'}
        self.assertEqual(self.post('/admin/recovery/demo-actions',body).status_code,200);data=self.get('/admin/recovery').json['data']
        self.assertEqual(data['counts']['attempts'],1);self.assertEqual(data['attempts'][0]['status'],'simulated_success');self.assertEqual(data['migrations'][0]['from_worker'],'pi03');self.assertEqual(data['migrations'][0]['to_worker'],'pi01')
        kinds=[e['kind'] for e in data['events']];self.assertLess(kinds.index('training_state_restored'),kinds.index('checkpoint_copied'));self.assertIn('checkpoint_selected',kinds);self.assertIn('job_migrated',kinds)
        self.assertEqual(data['nodes'][2]['electrical_power_state'],'unknown');self.assertEqual(data['nodes'][2]['connectivity'],'online')
    def test_action_retry_survives_reopen_and_conflicts_do_not_duplicate(self):
        body={'node_id':'pi03','action':'simulate_recovery','request_id':'persistent-request-01','expected_mode':'demo'}
        first=self.post('/admin/recovery/demo-actions',body).json['data']
        self.app=create_app(self.values);self.client=self.app.test_client();self.csrf=self.get('/auth/session').json['data']['csrf'];self.login('demo-admin')
        second=self.post('/admin/recovery/demo-actions',body);self.assertEqual(second.json['data'],first)
        conflict=self.post('/admin/recovery/demo-actions',{**body,'action':'simulate_power_off'});self.assertEqual(conflict.status_code,409)
        self.assertEqual(self.get('/admin/recovery').json['data']['counts']['attempts'],1)
    def test_duration_dedup_critical_warning_and_local_notifications(self):
        self.evaluate('healthy',3);self.evaluate('warning',2);self.assertEqual(self.get('/admin/alerts').json['data']['counts']['active'],0)
        self.evaluate('warning',1);alerts=self.get('/admin/alerts').json['data'];self.assertEqual(alerts['counts']['active'],15)
        self.evaluate('warning',3);self.assertEqual(self.get('/admin/alerts').json['data']['counts']['active'],15)
        self.evaluate('critical',3);items=self.get('/admin/alerts').json['data']['items'];self.assertTrue(all(a['severity']=='critical' for a in items));self.assertEqual(len(items),15)
        self.assertTrue(any(e['kind']=='escalated' for e in self.get('/admin/alerts/history').json['data']['items']))
        self.assertIn('no external delivery',alerts['notifications'])
    def test_offline_alert_and_recovery_failure_timeline(self):
        self.evaluate('healthy',3);self.evaluate('worker_offline',2)
        data=self.get('/admin/alerts?rule_id=worker_offline&status=active&entity_id=pi03').json['data'];self.assertEqual(data['filtered_count'],1);self.assertEqual(data['items'][0]['severity'],'critical')
        self.assertTrue(any(e['kind']=='worker_offline_detected' for e in self.get('/admin/recovery').json['data']['events']))
    def test_ack_filters_resolved_history_and_database_persistence(self):
        self.evaluate('warning',3);items=self.get('/admin/alerts?severity=warning&rule_id=cpu').json['data']['items'];identity=items[0]['id']
        for _ in range(2):self.assertEqual(self.post(f'/admin/alerts/{identity}/acknowledge',{}).status_code,200)
        history=self.get('/admin/alerts/history?kind=acknowledged').json['data']['items'];self.assertEqual(len(history),1)
        self.assertEqual(len(self.get('/admin/alerts?acknowledgment=acknowledged').json['data']['items']),1)
        self.app=create_app(self.values);self.client=self.app.test_client();self.csrf=self.get('/auth/session').json['data']['csrf'];self.login('demo-admin')
        self.assertEqual(len(self.get('/admin/alerts?acknowledgment=acknowledged').json['data']['items']),1)
        self.evaluate('healthy',3);self.assertEqual(self.post(f'/admin/alerts/{identity}/acknowledge',{}).status_code,409)
        self.assertGreater(self.get('/admin/alerts?status=resolved').json['data']['filtered_count'],0)
    def test_rule_revision_and_configuration_change_are_not_health_recovery(self):
        self.evaluate('warning',3);rule=next(r for r in self.get('/admin/alerts/rules').json['data']['items'] if r['id']=='cpu')
        body={k:rule[k] for k in ('revision','warning','critical','hysteresis','duration_seconds','resolve_seconds','enabled')};body['warning']=82
        path=PREFIX+'/admin/alerts/rules/cpu';response=self.client.put(path,json=body,headers={'X-CSRF-Token':self.csrf});self.assertEqual(response.status_code,200);self.assertEqual(response.json['data']['rule']['revision'],2)
        self.assertEqual(self.client.put(path,json=body,headers={'X-CSRF-Token':self.csrf}).status_code,409)
        self.assertTrue(all(a['resolution_reason']=='configuration_changed' for a in self.get('/admin/alerts?status=resolved&rule_id=cpu').json['data']['items']))
        self.assertTrue(self.get('/admin/alerts/history?kind=configuration_superseded').json['data']['items'])
    def test_missing_and_stale_samples_do_not_clear_active_alerts(self):
        self.evaluate('warning',3);before=self.get('/admin/alerts').json['data']['counts']['active']
        for scenario,quality in (('missing','missing'),('stale','stale')):
            self.evaluate(scenario,3);data=self.get('/admin/alerts').json['data'];self.assertEqual(data['counts']['active'],before);self.assertTrue(all(a['data_status']==quality for a in data['items']))
    def test_invalid_rules_scenarios_queries_and_request_shapes_fail(self):
        for body in ({'scenario':'reboot','steps':3},{'scenario':'warning','steps':True},{'scenario':'critical','steps':32},{'scenario':'warning','steps':3,'owner':'student'}):self.assertEqual(self.post('/admin/alerts/demo-evaluate',body).status_code,400)
        for query in ('status=invalid','severity=invalid','entity_id=../../etc/passwd','limit=0','status=active&status=resolved'):
            self.assertEqual(self.get('/admin/alerts?'+query).status_code,400)
        self.assertEqual(self.get('/admin/alerts/history?kind=invalid').status_code,400)
        self.assertEqual(self.post('/admin/recovery/demo-actions',{'node_id':'pi01','action':'reboot','request_id':'invalid-real-reboot','expected_mode':'demo'}).status_code,400)
    def test_student_and_missing_csrf_never_mutate(self):
        self.assertEqual(self.client.post(PREFIX+'/admin/alerts/demo-evaluate',json={'scenario':'critical','steps':3}).status_code,403)
        self.login('demo-student')
        for path in ('/admin/recovery','/admin/alerts','/admin/alerts/rules','/admin/alerts/history'):self.assertEqual(self.get(path).status_code,403)
        self.assertEqual(self.post('/admin/recovery/demo-actions',{'node_id':'pi01','action':'simulate_recovery','request_id':'not-allowed-student','expected_mode':'demo'}).status_code,403)
    def test_live_and_hybrid_controls_and_reads_fail_before_source_or_db(self):
        for mode in ('live','hybrid'):
            client=create_app({**self.values,'MONITORING_MODE':mode,'MONITORING_DATABASE':self.root/(mode+'.sqlite3')}).test_client()
            with patch('monitoring.operations_api.transaction',side_effect=AssertionError('must not open DB')):
                for path in ('/admin/recovery','/admin/alerts','/admin/alerts/rules','/admin/alerts/history'):self.assertEqual(client.get(PREFIX+path).status_code,503)
                self.assertEqual(client.post(PREFIX+'/admin/recovery/demo-actions',json={}).status_code,403)
                self.assertEqual(client.post(PREFIX+'/admin/alerts/demo-evaluate',json={}).status_code,503)
                self.assertEqual(client.put(PREFIX+'/admin/alerts/rules/cpu',json={}).status_code,503)
    def test_new_route_and_capabilities(self):
        data=self.get('/capabilities').json['data'];self.assertEqual(data['phase'],10);self.assertTrue(data['features']['alert_ui']);self.assertTrue(data['features']['recovery_ui']);self.assertFalse(data['features']['power_control']);self.assertFalse(data['features']['live_power_controls'])
        for path in ('/recovery','/power','/alerts'):
            result=self.client.get(path);self.assertEqual(result.status_code,200);self.assertIn(b'<div id="root"></div>',result.data);result.close()

if __name__=='__main__':unittest.main()

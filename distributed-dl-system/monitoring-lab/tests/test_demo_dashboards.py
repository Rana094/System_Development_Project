from contextlib import closing
from pathlib import Path
import socket
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'backend'))
from monitoring import create_app, demo

AT = 1795000000
PREFIX = '/api/monitoring/v1'


class DemoDashboardTests(unittest.TestCase):
    def setUp(self):
        (ROOT / 'var/tests').mkdir(parents=True, exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=ROOT / 'var/tests')
        self.addCleanup(self.temp.cleanup)
        self.values = {'TESTING': True, 'MONITORING_MODE': 'demo', 'MONITORING_BIND': '127.0.0.1',
                       'MONITORING_PORT': '8091', 'MONITORING_DATABASE': str(Path(self.temp.name)/'demo.sqlite3')}
        self.app = create_app(self.values)
        self.client = self.app.test_client()
        clock = patch('monitoring.demo.time.time', return_value=AT)
        clock.start(); self.addCleanup(clock.stop)
        self.session = self.client.get(PREFIX+'/auth/session').json['data']

    def get(self, path, query=None):
        return self.client.get(PREFIX+path, query_string=query)

    def switch(self, identity):
        result = self.client.post(PREFIX+'/auth/login', json={'identity': identity}, headers={'X-CSRF-Token': self.session['csrf']})
        self.assertEqual(result.status_code, 200, result.json)
        self.session = result.json['data']

    def query(self, worker='pi01', name='node.cpu.utilization'):
        return {'name': name, 'scope': 'node', 'entity_id': worker, 'from': demo.stamp(AT-900),
                'to': demo.stamp(AT), 'step_seconds': '15'}

    def test_bootstrap_defaults_to_synthetic_student_not_admin(self):
        self.assertEqual(self.session['principal']['role'], 'student')
        self.assertEqual(self.session['principal']['owner'], 'demo-student')
        self.assertTrue(self.session['csrf'])

    def test_anonymous_and_live_cannot_read_demo_data(self):
        anonymous = self.app.test_client()
        self.assertEqual(anonymous.get(PREFIX+'/overview').status_code, 401)
        live = create_app({**self.values, 'MONITORING_MODE': 'live', 'MONITORING_DATABASE': str(Path(self.temp.name)/'live.sqlite3')}).test_client()
        self.assertIsNone(live.get(PREFIX+'/auth/session').json['data']['principal'])
        for path in ['/overview', '/nodes', '/nodes/pi01', '/metrics/history']:
            result = live.get(PREFIX+path)
            self.assertEqual(result.status_code, 503)
            self.assertEqual(result.json['error']['code'], 'SOURCE_UNAVAILABLE')

    def test_overview_counts_and_scope(self):
        response = self.get('/overview')
        summary = response.json['data']['summary']
        self.assertTrue(response.json['meta']['partial'])
        self.assertEqual((summary['configured_workers'], summary['online_workers'], summary['offline_workers'], summary['stale_workers']), (3,2,1,1))
        self.assertEqual((summary['running_jobs'], summary['queued_jobs'], summary['job_scope']), (1,1,'own'))
        self.assertNotIn('demo-job-102', response.text)
        self.assertNotIn('Distributed experiment', response.text)

    def test_admin_counts_and_revocation_are_server_enforced(self):
        self.switch('demo-admin')
        summary = self.get('/overview').json['data']['summary']
        self.assertEqual((summary['running_jobs'], summary['queued_jobs'], summary['job_scope']), (2,2,'cluster'))
        self.assertTrue(self.get('/nodes/pi01').json['data']['processes'])
        self.switch('demo-student')
        self.assertIsNone(self.get('/nodes/pi01').json['data']['processes'])
        self.assertNotIn('demo-job-102', self.get('/overview').text)

    def test_offline_worker_has_null_current_metrics_not_zeros(self):
        worker = self.get('/nodes/pi03').json['data']['node']
        self.assertEqual(worker['state'], 'offline')
        self.assertTrue(all(item['value'] is None and item['status'] == 'unavailable' for item in worker['metrics'].values()))
        self.assertNotEqual(worker['last_seen_at'], worker['snapshot_at'])

    def test_stale_worker_retains_old_measurement_and_missing_temperature(self):
        worker = self.get('/nodes/pi02').json['data']['node']
        cpu = worker['metrics']['node.cpu.utilization']
        self.assertEqual(cpu['age_seconds'], 90)
        self.assertEqual(cpu['status'], 'stale')
        self.assertIsNotNone(cpu['value'])
        temperature = worker['metrics']['node.temperature']
        self.assertIsNone(temperature['value'])
        self.assertEqual(temperature['status'], 'unavailable')
        self.assertIn('missing_sensor', temperature['quality_flags'])

    def test_aggregate_excludes_stale_and_offline_with_coverage(self):
        data = self.get('/overview').json['data']
        self.assertEqual(data['summary']['metrics']['cluster.cpu.utilization']['value'], data['nodes'][0]['metrics']['node.cpu.utilization']['value'])
        self.assertEqual(data['summary']['metrics']['cluster.cpu.utilization']['dimensions'], {'covered_nodes':1,'configured_nodes':3})

    def test_nodes_list_and_all_worker_details(self):
        result = self.get('/nodes').json['data']
        self.assertEqual([worker['id'] for worker in result['items']], ['pi01','pi02','pi03'])
        for worker in result['items']:
            self.assertEqual(self.get('/nodes/'+worker['id']).json['data']['node'], worker)
        self.assertEqual(self.get('/nodes/not-a-worker').status_code, 404)

    def test_snapshots_and_history_are_deterministic(self):
        self.assertEqual(self.get('/overview', {'at':demo.stamp(AT)}).json['data'], self.get('/overview', {'at':demo.stamp(AT)}).json['data'])
        query = self.query()
        first = self.get('/metrics/history', query).json['data']
        self.assertEqual(first, self.get('/metrics/history',query).json['data'])
        self.assertEqual(len(first['items']),61)
        values = [item['value'] for item in first['items']]
        self.assertGreater(len(set(values)),20)
        self.assertEqual(values[-1], self.get('/nodes/pi01').json['data']['node']['metrics'][query['name']]['value'])

    def test_history_is_ordered_and_explicitly_simulated(self):
        items = self.get('/metrics/history',self.query()).json['data']['items']
        self.assertEqual([item['sample_at'] for item in items],sorted(item['sample_at'] for item in items))
        for item in items:
            self.assertEqual(item['origin'],'simulated')
            self.assertEqual(item['unit'],'percent')
            self.assertEqual(item['source']['id'],'demo-v1')
            self.assertGreaterEqual(item['value'],0)
            self.assertLessEqual(item['value'],100)

    def test_offline_and_stale_history_have_gaps(self):
        for worker in ['pi02','pi03']:
            items = self.get('/metrics/history',self.query(worker)).json['data']['items']
            self.assertIsNone(items[-1]['value'])
            self.assertIn('history_gap',items[-1]['quality_flags'])
            self.assertIsNotNone(items[0]['value'])

    def test_missing_metric_history_is_not_fabricated(self):
        items = self.get('/metrics/history',self.query('pi02','node.temperature')).json['data']['items']
        self.assertTrue(all(item['value'] is None for item in items))

    def test_actual_origin_filter_does_not_relabel_demo(self):
        result = self.get('/metrics/history',{**self.query(),'origin':'actual'})
        self.assertEqual(result.status_code,200)
        self.assertEqual(result.json['data']['items'],[])

    def test_history_validation_and_bounds(self):
        invalid = [{'step_seconds':'0'}, {'step_seconds':'nan'}, {'step_seconds':'3601'}, {'step_seconds':'5','from':demo.stamp(AT-86400)},
                   {'from':demo.stamp(AT)}, {'to':demo.stamp(AT+60)}, {'from':'invalid'}, {'from':'2026-11-18T12:00:00'},
                   {'name':'invented.metric'}, {'entity_id':'pi99'}, {'scope':'arbitrary'}, {'source_id':'http://pi01'}, {'owner':'demo-peer'}]
        for change in invalid:
            with self.subTest(change=change):
                response = self.get('/metrics/history',{**self.query(),**change})
                self.assertIn(response.status_code,(400,404))
                self.assertTrue(response.is_json)
        self.assertEqual(self.get('/metrics/history').status_code,400)
        self.assertEqual(self.get('/nodes?at=x&at=y').status_code,400)

    def test_cluster_history_and_latest_share_snapshot(self):
        query={**self.query(),'name':'cluster.cpu.utilization','scope':'cluster','entity_id':'cluster'}
        result=self.get('/metrics/history',query).json['data']
        latest=self.get('/metrics/latest',{'name':query['name'],'scope':'cluster','entity_id':'cluster'}).json['data']['items'][0]
        self.assertEqual(result['items'][-1]['value'], latest['value'])
        self.assertEqual(latest['origin'],'simulated')

    def test_privileged_records_are_absent_for_students(self):
        result=self.get('/nodes/pi01').json['data']
        for key in ['processes','storage','nfs_mounts','logs']:
            self.assertIsNone(result[key])
        self.assertEqual(result['restricted_sections'],['processes','storage','nfs','logs'])
        self.assertEqual(self.get('/nodes/pi02').json['data']['jobs'],[])

    def test_admin_can_inspect_fixture_sections_and_offline_is_empty(self):
        self.switch('demo-admin')
        data=self.get('/nodes/pi01').json['data']
        for key in ['processes','storage','nfs_mounts','logs']:
            self.assertTrue(data[key])
            self.assertEqual(data[key][0]['origin'],'simulated')
        self.assertEqual(data['nfs_mounts'][0]['io_status'],'untested')
        offline=self.get('/nodes/pi03').json['data']
        self.assertTrue(all(offline[key] == [] for key in ['processes','storage','nfs_mounts','logs']))

    def test_csrf_rotation_spoofing_and_logout(self):
        self.assertEqual(self.client.post(PREFIX+'/auth/login',json={'identity':'demo-admin'}).status_code,403)
        old=self.session['csrf']; self.switch('demo-admin')
        self.assertNotEqual(old,self.session['csrf'])
        self.assertEqual(self.client.post(PREFIX+'/auth/logout',headers={'X-CSRF-Token':old}).status_code,403)
        for identity in ['admin', [], {'role':'admin'}]:
            response=self.client.post(PREFIX+'/auth/login',json={'identity':identity},headers={'X-CSRF-Token':self.session['csrf']})
            self.assertEqual(response.status_code,400)
        self.assertEqual(self.client.post(PREFIX+'/auth/logout',headers={'X-CSRF-Token':self.session['csrf']}).status_code,200)
        self.assertEqual(self.get('/overview').status_code,401)

    def test_peer_ownership_and_query_spoofing(self):
        self.switch('demo-peer')
        result=self.get('/overview')
        self.assertIn('demo-job-102',result.text)
        self.assertNotIn('demo-job-101',result.text)
        self.assertEqual(self.get('/overview',{'owner':'demo-student'}).status_code,400)

    def test_unauthenticated_headers_do_not_grant_admin(self):
        response=self.client.get(PREFIX+'/nodes/pi01',headers={'X-Role':'admin','X-Owner':'demo-admin'})
        self.assertIsNone(response.json['data']['logs'])

    def test_identity_switch_rate_limit_and_cookie_boundary(self):
        result=self.app.test_client().get(PREFIX+'/auth/session')
        cookie=result.headers['Set-Cookie']
        self.assertIn('HttpOnly',cookie)
        self.assertIn('SameSite=Strict',cookie)
        self.assertIn('Path=/api/monitoring/v1',cookie)
        self.assertNotIn('Set-Cookie',self.get('/overview').headers)
        for _ in range(10):
            self.switch('demo-student')
        result=self.client.post(PREFIX+'/auth/login',json={'identity':'demo-admin'},headers={'X-CSRF-Token':self.session['csrf']})
        self.assertEqual(result.status_code,429)

    def test_demo_sources_need_no_sockets_or_database_queries(self):
        path=Path(self.values['MONITORING_DATABASE']); before=path.read_bytes()
        with patch.object(socket.socket,'connect',side_effect=AssertionError('Network forbidden')), \
                patch('sqlite3.connect',side_effect=AssertionError('Source database access forbidden')):
            self.assertEqual(self.get('/overview').status_code,200)
            self.assertEqual(self.get('/metrics/history',self.query()).status_code,200)
        self.assertEqual(path.read_bytes(),before)
        with closing(sqlite3.connect(path)) as db:
            self.assertEqual(db.execute('SELECT MAX(version) FROM schema_migrations').fetchone()[0],3)


if __name__ == '__main__':
    unittest.main()

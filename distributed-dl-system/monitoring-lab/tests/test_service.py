"""Real loopback startup, deep links and safe process lifecycle; no external hosts."""
import importlib.util
from http.cookiejar import CookieJar
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import unittest
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('monitoring_service', ROOT / 'scripts/service.py')
service = importlib.util.module_from_spec(spec)
spec.loader.exec_module(service)


class ServiceTests(unittest.TestCase):
    def setUp(self):
        if service.owned(service.existing_record()):
            self.fail('Stop the running Monitoring Lab instance before lifecycle tests; no existing process was changed')
        (ROOT / 'var/tests').mkdir(parents=True, exist_ok=True)
        self.temporary = tempfile.TemporaryDirectory(dir=ROOT / 'var/tests')
        self.addCleanup(self.temporary.cleanup)
        self.env = {**os.environ, 'MONITORING_MODE': 'live', 'MONITORING_BIND': '127.0.0.1',
                    'MONITORING_PORT': '8091', 'PYTHONDONTWRITEBYTECODE': '1',
                    'MONITORING_DATABASE': str(Path(self.temporary.name) / 'smoke.sqlite3')}
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), urllib.request.HTTPCookieProcessor(CookieJar()))
        self.addCleanup(self.stop_owned)

    def command(self, script, *args):
        return subprocess.run([str(ROOT / script), *args], cwd=ROOT, env=self.env,
                              capture_output=True, text=True, timeout=90)

    def stop_owned(self):
        if service.owned(service.existing_record()):
            result = self.command('stop_monitoring.sh')
            if result.returncode:
                raise AssertionError(result.stderr)

    def read(self, path):
        with self.opener.open('http://127.0.0.1:' + self.env['MONITORING_PORT'] + path, timeout=3) as response:
            return response.status, response.read()

    def test_default_start_build_api_deep_links_duplicate_and_stop(self):
        # Exercise the normal user-facing build/start path on the required default port.
        result = self.command('start_demo.sh')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('127.0.0.1:8091', result.stdout)
        record = service.existing_record()
        self.assertTrue(service.owned(record))
        status, data = self.read('/api/monitoring/v1/health')
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(data)['mode'], 'demo')  # start_demo overrides live environment.
        for path in ['/', '/nodes', '/jobs', '/scheduler', '/checkpoints', '/recovery', '/cache', '/nfs', '/power', '/settings', '/experiments', '/reports', '/alerts']:
            status, html = self.read(path)
            self.assertEqual(status, 200)
            self.assertIn(b'<div id="root"></div>', html)
        status, data = self.read('/api/monitoring/v1/capabilities')
        self.assertFalse(json.loads(data)['data']['features']['collectors'])
        status, data = self.read('/api/monitoring/v1/auth/session')
        self.assertEqual(json.loads(data)['data']['principal']['role'], 'student')
        csrf = json.loads(data)['data']['csrf']
        status, data = self.read('/api/monitoring/v1/overview')
        summary = json.loads(data)['data']['summary']
        self.assertEqual((summary['configured_workers'],summary['offline_workers']), (3,1))
        status, data = self.read('/api/monitoring/v1/nodes/pi03')
        self.assertIsNone(json.loads(data)['data']['node']['metrics']['node.cpu.utilization']['value'])
        self.assertEqual(self.read('/nodes/pi02?range=1h&tab=resources')[0], 200)
        login = urllib.request.Request('http://127.0.0.1:' + self.env['MONITORING_PORT'] + '/api/monitoring/v1/auth/login',
                                       data=json.dumps({'identity': 'demo-admin'}).encode(),
                                       headers={'Content-Type': 'application/json', 'X-CSRF-Token': csrf})
        with self.opener.open(login, timeout=3) as response:
            self.assertEqual(response.status, 200)
            csrf = json.load(response)['data']['csrf']
        status, data = self.read('/api/monitoring/v1/admin/nfs?scenario=unavailable_mount&worker_id=pi03')
        nfs = json.loads(data)['data']
        self.assertEqual((status, nfs['summary']['unavailable']), (200, 1))
        self.assertIsNone(nfs['mounts'][0]['metrics']['nfs.read.payload_rate']['value'])
        self.assertFalse(nfs['server']['server_metrics_available'])
        self.assertEqual(self.read('/nfs?scenario=counter_reset&mount_id=pi01-scratch')[0], 200)
        status, data = self.read('/api/monitoring/v1/admin/cache')
        cache = json.loads(data)['data']['application']
        self.assertEqual(status, 200)
        self.assertEqual([row['cached_bytes'] for row in cache['datasets'][0]['workers']], [502000000, 500000000, 0])
        status, data = self.read('/api/monitoring/v1/admin/cache/datasets/demo-502?scenario=verified_chunks')
        self.assertEqual(json.loads(data)['data']['dataset']['workers'][1]['files'][0]['proof'], 'verified_chunks')
        self.assertEqual(self.read('/cache/datasets/demo-502?worker_id=pi02')[0], 200)
        status, data = self.read('/api/monitoring/v1/jobs?status=RUNNING')
        self.assertEqual(len(json.loads(data)['data']['items']), 2)
        status, data = self.read('/api/monitoring/v1/jobs/demo-job-102')
        job = json.loads(data)['data']['job']
        self.assertEqual(job['world_size'], 3)
        self.assertEqual(len(job['attempts'][0]['ranks']), 3)
        self.assertIsNone(job['latest_metrics']['job.training.samples_rate']['value'])
        status, data = self.read('/api/monitoring/v1/admin/scheduler/decisions/decision-104')
        self.assertIsNone(json.loads(data)['data']['decision']['recorded_reasons'])
        self.assertEqual(self.read('/jobs/demo-job-102?attempt=1&rank=2')[0], 200)
        status, data = self.read('/api/monitoring/v1/experiments')
        experiments = json.loads(data)['data']
        self.assertEqual((status, len(experiments['items'])), (200, 12))
        self.assertTrue(experiments['comparison']['valid'])
        for kind in ('cluster','nfs','cache','jobs','recovery','experiments','alerts'):
            status, data = self.read('/api/monitoring/v1/reports/' + kind)
            self.assertIn('SIMULATED', json.loads(data)['data']['watermark'])
            status, data = self.read('/api/monitoring/v1/reports/' + kind + '/export?format=csv')
            self.assertEqual(status, 200)
            self.assertIn(b'SIMULATED', data)
        # Completed Phase6: real HTTP evaluation/ack/persistence; no hardware source.
        status, data = self.read('/api/monitoring/v1/admin/alerts/rules')
        self.assertEqual(len(json.loads(data)['data']['items']), 8)
        evaluation = urllib.request.Request('http://127.0.0.1:' + self.env['MONITORING_PORT'] + '/api/monitoring/v1/admin/alerts/demo-evaluate',
            data=json.dumps({'scenario':'critical','steps':3}).encode(), headers={'Content-Type':'application/json','X-CSRF-Token':csrf})
        with self.opener.open(evaluation,timeout=3) as response:self.assertEqual(json.load(response)['data']['origin'],'simulated')
        status, data = self.read('/api/monitoring/v1/admin/alerts?status=active&rule_id=cpu')
        phase6_alert_id=json.loads(data)['data']['items'][0]['id']
        acknowledgment=urllib.request.Request('http://127.0.0.1:' + self.env['MONITORING_PORT'] + f'/api/monitoring/v1/admin/alerts/{phase6_alert_id}/acknowledge',
            data=b'{}',headers={'Content-Type':'application/json','X-CSRF-Token':csrf})
        with self.opener.open(acknowledgment,timeout=3) as response:self.assertEqual(json.load(response)['data']['result'],'acknowledged')
        repeated = self.command('start_demo.sh', '--no-build')
        self.assertEqual(repeated.returncode, 0)
        self.assertIn('already running', repeated.stdout)
        self.assertEqual(service.existing_record()['pid'], record['pid'])
        stopped = self.command('stop_monitoring.sh')
        self.assertEqual(stopped.returncode, 0, stopped.stderr)
        self.assertFalse(service.owned(record))
        self.assertIn('no signal sent', self.command('stop_monitoring.sh').stdout)
        # A freshly stopped port can still have TIME_WAIT connections.
        restarted = self.command('start_demo.sh', '--no-build')
        self.assertEqual(restarted.returncode, 0, restarted.stdout + restarted.stderr)
        self.assertEqual(self.read('/api/monitoring/v1/health')[0], 200)
        status, data = self.read('/api/monitoring/v1/admin/alerts?acknowledgment=acknowledged')
        self.assertTrue(any(row['id']==phase6_alert_id for row in json.loads(data)['data']['items']))

    def test_configured_port(self):
        with socket.socket() as probe:
            probe.bind(('127.0.0.1', 0))
            self.env['MONITORING_PORT'] = str(probe.getsockname()[1])
        result = self.command('start_demo.sh', '--no-build')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.read('/api/monitoring/v1/health')[0], 200)

    def test_occupied_port_fails_without_touching_listener(self):
        with socket.socket() as listener:
            listener.bind(('127.0.0.1', 0)); listener.listen(1)
            self.env['MONITORING_PORT'] = str(listener.getsockname()[1])
            result = self.command('start_demo.sh', '--no-build')
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('Address already in use', result.stderr)
            self.assertEqual(listener.getsockopt(socket.SOL_SOCKET, socket.SO_ACCEPTCONN), 1)

    def test_stale_record_cannot_signal_unrelated_process(self):
        service.RUN.mkdir(parents=True, exist_ok=True)
        old = service.RECORD.read_bytes() if service.RECORD.exists() else None
        self.addCleanup(lambda: service.RECORD.write_bytes(old) if old is not None else service.RECORD.unlink(missing_ok=True))
        service.RECORD.write_text(json.dumps({'pid': os.getpid(), 'start_ticks': service.start_ticks(os.getpid()), 'url': 'unused'}))
        result = self.command('stop_monitoring.sh')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('no signal sent', result.stdout)
        self.assertTrue(Path(f'/proc/{os.getpid()}').exists())


if __name__ == '__main__':
    unittest.main()

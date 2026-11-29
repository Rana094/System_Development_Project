from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'backend'))
from monitoring import create_app
from monitoring.config import PROJECT_ROOT, load_settings
from monitoring.database import initialize_database, schema_version

PAGE_PATHS = ['/', '/nodes', '/jobs', '/scheduler', '/checkpoints', '/recovery', '/cache', '/nfs', '/power', '/settings']


class FoundationTests(unittest.TestCase):
    def setUp(self):
        (ROOT / 'var/tests').mkdir(parents=True, exist_ok=True)
        self.temporary = tempfile.TemporaryDirectory(dir=ROOT / 'var/tests')
        self.addCleanup(self.temporary.cleanup)
        self.directory = Path(self.temporary.name)
        self.values = {'TESTING': True, 'MONITORING_MODE': 'demo', 'MONITORING_BIND': '127.0.0.1',
                       'MONITORING_PORT': '8091', 'MONITORING_DATABASE': self.directory / 'monitoring.sqlite3'}
        self.app = create_app(self.values)
        self.client = self.app.test_client()
        self.settings = self.app.config['MONITORING_SETTINGS']

    def test_defaults(self):
        with patch.dict(os.environ, {}, clear=True), patch('monitoring.config.dotenv_values', return_value={}):
            settings = load_settings()
        self.assertEqual((settings.mode, settings.bind, settings.port), ('demo', '127.0.0.1', 8091))
        self.assertEqual(settings.database, ROOT / 'var/demo/monitoring.sqlite3')

    def test_factory_is_independent_per_instance(self):
        live = create_app({**self.values, 'MONITORING_MODE': 'live', 'MONITORING_PORT': 8191,
                           'MONITORING_DATABASE': self.directory / 'live.sqlite3'})
        self.assertEqual(live.config['MONITORING_SETTINGS'].mode, 'live')
        self.assertEqual(self.settings.mode, 'demo')
        response = live.test_client().get('/api/monitoring/v1/capabilities').json
        self.assertEqual(response['mode'], 'live')
        self.assertFalse(response['data']['features']['collectors'])
        self.assertFalse(response['data']['features']['live_sources'])

    def test_invalid_configuration_rejected(self):
        for key, value in [('MONITORING_MODE', 'automatic'), ('MONITORING_BIND', '0.0.0.0'),
                           ('MONITORING_BIND', '192.168.1.1'), ('MONITORING_PORT', 'abc'),
                           ('MONITORING_PORT', '0'), ('MONITORING_PORT', '65536')]:
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                create_app({**self.values, key: value})

    def test_database_cannot_escape_project(self):
        for path in ['../controller/jobs.db', '/tmp/original.db']:
            with self.subTest(path=path), self.assertRaises(ValueError):
                create_app({**self.values, 'MONITORING_DATABASE': path})

    def test_database_rejects_symlink_escape(self):
        link = self.directory / 'outside'
        link.symlink_to(ROOT.parent / 'controller', target_is_directory=True)
        with self.assertRaises(ValueError):
            create_app({**self.values, 'MONITORING_DATABASE': link / 'jobs.db'})

    def test_health_envelope_and_headers(self):
        result = self.client.get('/api/monitoring/v1/health')
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.json['data'], {'status': 'ok', 'service': 'monitoring-lab'})
        self.assertEqual(result.json['api_version'], '1')
        self.assertEqual(result.json['mode'], 'demo')
        self.assertTrue(result.json['generated_at'].endswith('Z'))
        self.assertEqual(len(result.json['request_id']), 32)
        self.assertEqual(result.headers['X-Request-ID'], result.json['request_id'])
        self.assertEqual(result.headers['Cache-Control'], 'no-store')
        self.assertEqual(result.headers['X-Content-Type-Options'], 'nosniff')
        self.assertIn("frame-ancestors 'none'", result.headers['Content-Security-Policy'])
        self.assertNotIn('Set-Cookie', result.headers)

    def test_capabilities_are_honest_and_public(self):
        result = self.client.get('/api/monitoring/v1/capabilities').json
        self.assertEqual(result['data']['phase'], 10)
        features = result['data']['features']
        self.assertTrue(features['page_shell'])
        for key in ('authentication', 'metrics', 'history', 'demo_dashboards', 'nfs_dashboard', 'cache_explorer', 'job_analytics', 'scheduler_decisions'):
            self.assertTrue(features[key])
        for key in ('collectors', 'live_sources', 'power_control'):
            self.assertFalse(features[key])
        self.assertNotIn(str(ROOT), json.dumps(result))

    def test_request_ids_are_generated_and_unique(self):
        first = self.client.get('/api/monitoring/v1/health', headers={'X-Request-ID': 'untrusted'}).json
        second = self.client.get('/api/monitoring/v1/health').json
        self.assertNotEqual(first['request_id'], second['request_id'])
        self.assertNotEqual(first['request_id'], 'untrusted')

    def test_unknown_and_unimplemented_apis_are_json_404(self):
        for path in ['/api', '/api/health', '/api/monitoring/v2/health', '/api/monitoring/v1/not-implemented',
                     '/api/monitoring/v1/admin/storage', '/api/monitoring/v1/auth/login']:
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 404)
                self.assertEqual(response.json['error']['code'], 'NOT_FOUND')
                self.assertFalse(response.json['error']['retryable'])
        self.assertEqual(self.client.get('/api/monitoring/v1/jobs').status_code, 401)

    def test_wrong_methods_never_mutate_database(self):
        before = self.settings.database.read_bytes()
        for method in ('post', 'put', 'delete', 'patch'):
            result = getattr(self.client, method)('/api/monitoring/v1/health')
            self.assertEqual(result.status_code, 405)
            self.assertEqual(result.json['error']['code'], 'METHOD_NOT_ALLOWED')
            self.assertIn('GET', result.headers['Allow'])
        self.assertEqual(self.settings.database.read_bytes(), before)

    def test_internal_errors_do_not_leak_details(self):
        def broken():
            raise ValueError('private-db-path secret')
        self.app.add_url_rule('/api/monitoring/v1/test-error', view_func=broken)
        with self.assertLogs(self.app.logger, level='ERROR'):
            response = self.client.get('/api/monitoring/v1/test-error')
        self.assertEqual(response.status_code, 500)
        self.assertEqual(response.json['error']['code'], 'INTERNAL_ERROR')
        self.assertNotIn('private-db-path', response.text)

    def test_pages_are_deep_linkable_with_built_assets(self):
        self.assertTrue((ROOT / 'frontend/dist/index.html').is_file(), 'Run pnpm build before backend routing tests')
        for path in PAGE_PATHS:
            with self.subTest(path=path):
                with self.client.get(path) as response:
                    self.assertEqual(response.status_code, 200)
                    self.assertIn('<div id="root"></div>', response.text)
                    self.assertIn('/assets/', response.text)

    def test_built_assets_are_served_and_missing_assets_are_not_html(self):
        assets = list((ROOT / 'frontend/dist/assets').glob('*.js'))
        self.assertTrue(assets)
        for path in assets:
            with self.client.get('/assets/' + path.name) as response:
                self.assertEqual(response.status_code, 200)
                self.assertIn('javascript', response.mimetype)
        for path in ['/assets/missing.js', '/favicon.ico', '/assets/../../.env']:
            self.assertEqual(self.client.get(path).status_code, 404)

    def test_missing_frontend_returns_actionable_503(self):
        original = Path.is_file
        def no_index(path):
            return False if path == ROOT / 'frontend/dist/index.html' else original(path)
        with patch.object(Path, 'is_file', no_index):
            response = self.client.get('/')
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json['error']['code'], 'FRONTEND_UNAVAILABLE')

    def test_migration_is_persistent_and_idempotent(self):
        self.assertEqual(schema_version(self.settings), 3)
        before = hashlib.sha256(self.settings.database.read_bytes()).hexdigest()
        initialize_database(self.settings)
        after = hashlib.sha256(self.settings.database.read_bytes()).hexdigest()
        self.assertEqual(before, after)
        with closing(sqlite3.connect(self.settings.database)) as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM schema_migrations').fetchone()[0], 3)
            self.assertEqual(db.execute("SELECT value FROM app_metadata WHERE key='mode'").fetchone(), ('demo',))

    def test_cross_mode_database_reuse_is_rejected_without_changes(self):
        before = self.settings.database.read_bytes()
        with self.assertRaisesRegex(ValueError, 'another mode'):
            create_app({**self.values, 'MONITORING_MODE': 'live'})
        self.assertEqual(self.settings.database.read_bytes(), before)

    def test_unknown_migration_is_rejected_without_repair(self):
        with sqlite3.connect(self.settings.database) as db:
            db.execute('UPDATE schema_migrations SET version=99 WHERE version=3')
        before = self.settings.database.read_bytes()
        with self.assertRaisesRegex(ValueError, 'Unsupported'):
            initialize_database(self.settings)
        self.assertEqual(self.settings.database.read_bytes(), before)

    def test_unrecognized_database_is_not_migrated(self):
        path = self.directory / 'unrelated.db'
        with sqlite3.connect(path) as db:
            db.execute('CREATE TABLE unrelated (id INTEGER)')
        before = path.read_bytes()
        with self.assertRaisesRegex(ValueError, 'unrecognized'):
            create_app({**self.values, 'MONITORING_DATABASE': path})
        self.assertEqual(path.read_bytes(), before)

    def test_demo_factory_and_requests_need_no_outbound_network(self):
        with patch('socket.socket.connect', side_effect=AssertionError('Outbound connection forbidden')):
            isolated = create_app({**self.values, 'MONITORING_DATABASE': self.directory / 'offline.sqlite3'})
            self.assertEqual(isolated.test_client().get('/api/monitoring/v1/health').status_code, 200)
            self.assertFalse(isolated.test_client().get('/api/monitoring/v1/capabilities').json['data']['features']['collectors'])

    def test_no_original_modules_imported(self):
        for name in ('job_store', 'student_portal', 'scheduler', 'hybrid_storage', 'agent', 'controller'):
            self.assertNotIn(name, sys.modules)


if __name__ == '__main__':
    unittest.main()

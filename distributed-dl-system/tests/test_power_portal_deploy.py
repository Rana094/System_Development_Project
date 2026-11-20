"""Mock-only portal installer rehearsal with disposable roots and fake systemctl."""
import importlib.util
from pathlib import Path
import os
import sqlite3
import tempfile
import types
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('power_deploy', ROOT / 'tools/deploy_remote_recovery_portal.py')
deploy = importlib.util.module_from_spec(spec)
spec.loader.exec_module(deploy)


class DeploymentTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.base = self.root / 'old-release'
        (self.base / 'app').mkdir(parents=True)
        (self.base / 'app/README.md').write_text('Original immutable release')
        self.dropin = self.root / 'units/portal.service.d/power.conf'
        self.dropin.parent.parent.mkdir(parents=True)
        self.state = self.root / 'old-state'
        self.state.mkdir()
        self.db = self.state / 'jobs.db'
        with sqlite3.connect(self.db) as db:
            db.execute('CREATE TABLE jobs(job_id TEXT,status TEXT)')
            db.execute("INSERT INTO jobs VALUES('retained','COMPLETED')")
            db.execute('CREATE TABLE portal_preparation(state TEXT)')
        self.config = self.root / 'original-config.json'
        import json
        self.config.write_text(json.dumps(dict(role='portal',code_root=str(self.base/'app'),state_root=str(self.state),bind_ip='192.168.1.2',port=8081)))
        for name,value in dict(BASE=self.base,OLD_CONFIG=self.config,DROPIN=self.dropin,
                               INSTALL_ROOT=self.root/'install',STATE_ROOT=self.root/'state').items():
            p=patch.object(deploy,name,value);p.start();self.addCleanup(p.stop)
        self.staged=deploy.stage(self.root/'staged')

    def test_staging_hash_verification_and_tamper_rejection(self):
        manifest,files=deploy.verify(self.staged)
        self.assertEqual(manifest['mode'],'mock')
        self.assertIn('controller/power_recovery.py',files)
        (self.staged/'app/controller/power_recovery.py').write_text('tampered')
        with self.assertRaises(ValueError):deploy.verify(self.staged)
        self.assertFalse(self.dropin.exists())

    def test_source_links_and_active_work_fail_closed(self):
        (self.base/'app/link').symlink_to(self.config)
        with self.assertRaises(ValueError):deploy.source_files(self.base/'app')
        with sqlite3.connect(self.db) as db:db.execute("UPDATE jobs SET status='RUNNING'")
        with self.assertRaises(RuntimeError):deploy.idle(self.db)
        with sqlite3.connect(self.db) as db:
            db.execute("UPDATE jobs SET status='COMPLETED'");db.execute("INSERT INTO portal_preparation VALUES('PENDING')")
        with self.assertRaises(RuntimeError):deploy.idle(self.db)

    def test_nonroot_cannot_install(self):
        with patch.object(deploy.os,'geteuid',return_value=1000):
            with self.assertRaises(PermissionError):deploy.apply(self.staged)

    def exercise_apply(self,fail):
        def command(*args):
            text=(str(self.base/'app/tools/hybrid_service.py')+' '+str(self.config)) if 'show' in args else 'active'
            return types.SimpleNamespace(stdout=text)
        outcome=[RuntimeError('mock postflight failure'),'old portal restored'] if fail else ['http://192.168.1.2:8081']
        identity=types.SimpleNamespace(pw_uid=os.getuid(),pw_gid=os.getgid())
        with patch.object(deploy.os,'geteuid',return_value=0),patch.object(deploy.os,'chown'), \
             patch.object(deploy.pwd,'getpwnam',return_value=identity), \
             patch.object(deploy,'command',side_effect=command) as commands, \
             patch.object(deploy,'postflight',side_effect=outcome):
            if fail:
                with self.assertRaises(RuntimeError):deploy.apply(self.staged)
                self.assertFalse(self.dropin.exists())
                self.assertIn(('systemctl','restart',deploy.UNIT),[c.args for c in commands.call_args_list])
            else:
                deploy.apply(self.staged)
                self.assertIn('POWER_RECOVERY_MODE=mock',self.dropin.read_text())
                self.assertIn('POWER_RECOVERY_CONFIG=',self.dropin.read_text())
                self.assertNotIn('dl-hybrid-controller.service',str(commands.call_args_list))
                self.assertNotIn('dl-hybrid-node.service',str(commands.call_args_list))
        with sqlite3.connect(self.db) as db:
            self.assertEqual(db.execute('SELECT * FROM jobs').fetchone(),('retained','COMPLETED'))
        backup=next((self.root/'state').glob('*/backup/jobs-before.db'))
        with sqlite3.connect(backup) as db:
            self.assertEqual(db.execute('SELECT * FROM jobs').fetchone(),('retained','COMPLETED'))

    def test_install_rehearsal_preserves_jobs_and_only_changes_portal(self):
        self.exercise_apply(False)

    def test_failed_postflight_rolls_back_service_override_without_restoring_database(self):
        self.exercise_apply(True)


if __name__=='__main__':unittest.main()

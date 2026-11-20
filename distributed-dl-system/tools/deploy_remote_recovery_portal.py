"""Stage a mock-only portal release, or explicitly install it with sudo.

Leaves the original release, dispatcher, workers, account store and job paths
unchanged. No passwordless pilot-maintenance privilege is reused for deployment.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import pwd
import shlex
import shutil
import sqlite3
import stat
import subprocess
import sys
import time
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
BASE = Path('/opt/dl-hybrid-pilot/pilot-20261111-074d980811f0')
OLD_CONFIG = Path('/var/lib/dl-hybrid-pilot/pilot-20261111-074d980811f0/controller/config-portal.json')
UNIT = 'dl-hybrid-portal.service'
DROPIN = Path('/etc/systemd/system/dl-hybrid-portal.service.d/60-remote-recovery-mock.conf')
INSTALL_ROOT = Path('/opt/dl-remote-recovery')
STATE_ROOT = Path('/var/lib/dl-remote-recovery')
OVERLAY = ('controller/student_portal.py', 'controller/power_config.py', 'controller/power_repository.py',
           'controller/power_transport.py', 'controller/power_recovery.py', 'controller/power_api.py',
           'controller/portal_static/index.html', 'controller/portal_static/portal.js',
           'controller/portal_static/power.js', 'controller/portal_static/power.css')


def digest(data):
    return hashlib.sha256(data).hexdigest()


def source_files(root):
    result = {}
    for path in sorted(root.rglob('*')):
        name = path.relative_to(root).as_posix()
        if '__pycache__' in path.parts or path.suffix in ('.pyc', '.db', '.lock'):
            continue
        info = path.lstat()
        if stat.S_ISDIR(info.st_mode):
            continue
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > 8 * 1024**2:
            raise ValueError('Unsafe or oversized source: ' + name)
        result[name] = path.read_bytes()
    if len(result) > 2048 or sum(map(len, result.values())) > 128 * 1024**2:
        raise ValueError('Source size limit exceeded')
    return result


def stage(output):
    files = source_files(BASE / 'app')
    for name in OVERLAY:
        path = ROOT / name
        if path.is_symlink() or not path.is_file():
            raise ValueError('Missing or linked overlay: ' + name)
        files[name] = path.read_bytes()
    hashes = {name: digest(data) for name, data in sorted(files.items())}
    release = 'mock-portal-' + digest(json.dumps(hashes, sort_keys=True).encode())[:16]
    target = output / release
    target.mkdir(parents=True, exist_ok=False)
    for name, data in files.items():
        path = target / 'app' / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    manifest = dict(version=1, release=release, mode='mock', base=str(BASE), files=hashes, overlay=list(OVERLAY))
    (target / 'review.json').write_text(json.dumps(manifest, indent=2) + '\n')
    print('Staged source only; no services or live state changed:', target)
    print('Install:', shlex.join(['sudo', '/usr/bin/python3', '-I', '-B', str(Path(__file__).resolve()), '--apply', str(target)]))
    return target


def verify(source):
    source = source.resolve(strict=True)
    if (source / 'review.json').is_symlink():
        raise ValueError('Linked review manifest')
    manifest = json.loads((source / 'review.json').read_text())
    files = source_files(source / 'app')
    hashes = {name: digest(data) for name, data in sorted(files.items())}
    expected = 'mock-portal-' + digest(json.dumps(hashes, sort_keys=True).encode())[:16]
    if (manifest.get('version') != 1 or manifest.get('mode') != 'mock' or manifest.get('base') != str(BASE)
            or manifest.get('overlay') != list(OVERLAY) or manifest.get('release') != expected
            or manifest.get('files') != hashes or not set(OVERLAY) <= files.keys()):
        raise ValueError('Staged source/review mismatch')
    return manifest, files


def command(*args):
    return subprocess.run(list(args), check=True, capture_output=True, text=True)


def idle(db_path):
    with sqlite3.connect(db_path.as_uri() + '?mode=ro', uri=True) as db:
        if db.execute("SELECT count(*) FROM jobs WHERE status IN ('QUEUED','SCHEDULED','RUNNING','CANCELLING')").fetchone()[0]:
            raise RuntimeError('Training/queued work is active; portal deployment refused')
        if db.execute("SELECT 1 FROM sqlite_master WHERE name='portal_preparation'").fetchone():
            if db.execute("SELECT count(*) FROM portal_preparation WHERE state IN ('PENDING','PREPARING')").fetchone()[0]:
                raise RuntimeError('Portal preparation is active; deployment refused')


def postflight(config, expect_new=True):
    url = f"http://{config['bind_ip']}:{config['port']}"
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    for _ in range(20):
        try:
            with opener.open(url + '/', timeout=2) as response:
                html = response.read(512 * 1024).decode()
            if expect_new and ('/static/power.js' not in html or 'menu-toggle' not in html):
                raise RuntimeError('Portal did not serve new navigation')
            with opener.open(url + '/api/session', timeout=2) as response:
                if not json.load(response).get('csrf'):
                    raise RuntimeError('Session endpoint failed')
            if expect_new:
                with opener.open(url + '/static/power.js', timeout=2) as response:
                    if b'MOCK MODE' not in response.read(256 * 1024):
                        raise RuntimeError('Missing recovery browser code')
            return url
        except Exception:
            time.sleep(0.5)
    raise RuntimeError('Portal postflight failed')


def apply(source):
    if os.geteuid() != 0:
        raise PermissionError('Installing the system portal requires sudo; staging does not')
    manifest, files = verify(source)
    if DROPIN.exists() or DROPIN.is_symlink():
        raise RuntimeError('Remote Recovery override already exists; inspect before another deployment')
    actual = command('systemctl', 'show', UNIT, '--property=ExecStart', '--value').stdout
    if str(BASE / 'app/tools/hybrid_service.py') not in actual or str(OLD_CONFIG) not in actual:
        raise RuntimeError('The active portal does not match the reviewed base release')
    if command('systemctl', 'is-active', UNIT).stdout.strip() != 'active':
        raise RuntimeError('Expected an active existing portal')
    config = json.loads(OLD_CONFIG.read_text())
    if config['role'] != 'portal' or config['code_root'] != str(BASE / 'app'):
        raise ValueError('Unexpected original portal configuration')
    database = Path(config['state_root']) / 'jobs.db'
    idle(database)
    release = INSTALL_ROOT / manifest['release']
    state = STATE_ROOT / manifest['release']
    release.mkdir(parents=True, exist_ok=False, mode=0o755)
    state.mkdir(parents=True, exist_ok=False, mode=0o755)
    for name, data in files.items():
        path = release / 'app' / name
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o755)
        path.write_bytes(data)
        path.chmod(0o644)
    (release / 'review.json').write_text(json.dumps(manifest, indent=2) + '\n')
    portal_dir = state / 'portal'
    portal_dir.mkdir(mode=0o700)
    identity = pwd.getpwnam('ml-publisher')
    os.chown(portal_dir, identity.pw_uid, identity.pw_gid)
    new_config = dict(config, code_root=str(release / 'app'))
    config_path = portal_dir / 'config.json'
    config_path.write_text(json.dumps(new_config, indent=2) + '\n')
    config_path.chmod(0o600)
    os.chown(config_path, identity.pw_uid, identity.pw_gid)
    backup = state / 'backup'
    backup.mkdir(mode=0o700)
    python = str(BASE / 'service/bin/python')
    dropin = ('[Service]\nWorkingDirectory=' + str(release / 'app') + '\n'
              'Environment=POWER_RECOVERY_MODE=mock\nEnvironment=POWER_RECOVERY_CONFIG=\n'
              'ExecStart=\nExecStart=' + python + ' -I -B ' + str(release / 'app/tools/hybrid_service.py') +
              ' --config ' + str(config_path) + '\n')
    stopped = False
    try:
        command('systemctl', 'stop', UNIT)
        stopped = True
        idle(database)  # Recheck after admissions/preparation have stopped.
        with sqlite3.connect(database.as_uri() + '?mode=ro', uri=True) as original:
            with sqlite3.connect(backup / 'jobs-before.db') as copied:
                original.backup(copied)
        shutil.copyfile(backup / 'jobs-before.db', backup / 'migration-rehearsal.db')
        # Rehearse only the new additive schema on a copy, with no portal/MQTT.
        script = ('import sys;sys.path.insert(0,sys.argv[1]);'
                  'from power_repository import PowerRecoveryRepository;PowerRecoveryRepository(sys.argv[2])')
        command(python, '-I', '-B', '-c', script, str(release / 'app/controller'), str(backup / 'migration-rehearsal.db'))
        DROPIN.parent.mkdir(exist_ok=True, mode=0o755)
        DROPIN.write_text(dropin)
        DROPIN.chmod(0o644)
        command('systemctl', 'daemon-reload')
        command('systemctl', 'start', UNIT)
        url = postflight(new_config)
    except BaseException:
        if stopped:
            DROPIN.unlink(missing_ok=True)
            command('systemctl', 'daemon-reload')
            command('systemctl', 'restart', UNIT)
            postflight(config, expect_new=False)
        raise
    receipt = dict(release=str(release), mode='mock', url=url, original_config=str(OLD_CONFIG),
                   backup=str(backup), dropin=str(DROPIN), installed_at=time.time())
    (state / 'installed.json').write_text(json.dumps(receipt, indent=2) + '\n')
    print('Installed and verified MOCK portal:', url)
    print('Sign in, then open the hamburger menu → Remote Recovery.')
    print('Original release and worker/controller services retained. Backup:', backup)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group()
    action.add_argument('--stage', type=Path, metavar='OUTPUT_PARENT')
    action.add_argument('--verify', type=Path, metavar='STAGED_RELEASE')
    action.add_argument('--apply', type=Path, metavar='STAGED_RELEASE')
    args = parser.parse_args()
    if args.apply:
        apply(args.apply)
    elif args.verify:
        manifest, _ = verify(args.verify)
        print('Verified staged MOCK source:', manifest['release'])
    else:
        stage(args.stage or ROOT / 'reports')


if __name__ == '__main__':
    main()

"""Linux local launch/stop helper. Signal only the exact child recorded here."""
import argparse
from contextlib import contextmanager
import fcntl
import json
import os
from pathlib import Path
import shutil
import signal
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'backend'))
from monitoring.config import load_settings

RUN = ROOT / 'var/run'
RECORD = RUN / 'service.json'


def start_ticks(pid):
    try:
        text = Path(f'/proc/{pid}/stat').read_text()
        fields = text.rsplit(')', 1)[1].split()
        return None if fields[0] == 'Z' else fields[19]
    except (OSError, IndexError):
        return None


def owned(record):
    pid = record.get('pid')
    if type(pid) is not int or pid <= 1 or start_ticks(pid) != record.get('start_ticks'):
        return False
    try:
        return b'monitoring' in Path(f'/proc/{pid}/cmdline').read_bytes().split(b'\0')
    except OSError:
        return False


@contextmanager
def operation_lock():
    RUN.mkdir(parents=True, exist_ok=True)
    with (RUN / 'service.lock').open('a') as stream:
        fcntl.flock(stream, fcntl.LOCK_EX)
        yield


def existing_record():
    try:
        record = json.loads(RECORD.read_text())
        return record if isinstance(record, dict) else {}
    except (OSError, ValueError):
        return {}


def stop():
    record = existing_record()
    if not owned(record):
        # Stale records never authorize killing a recycled or unrelated PID.
        print('No recorded Monitoring Lab process is running; no signal sent.')
        return
    os.kill(record['pid'], signal.SIGTERM)
    for _ in range(60):
        if not owned(record):
            RECORD.unlink(missing_ok=True)
            print('Monitoring Lab stopped.')
            return
        time.sleep(0.1)
    raise RuntimeError('Monitoring process did not stop within 6 seconds; no forced kill issued')


def start(no_build):
    record = existing_record()
    if owned(record):
        print(f"Monitoring Lab is already running at {record['url']}")
        return
    settings = load_settings({'MONITORING_MODE': 'demo'})
    if not no_build:
        manager = os.environ.get('PNPM_BIN') or shutil.which('pnpm')
        if not manager:
            raise ValueError('pnpm is required to build; install frontend dependencies and see README.md')
        subprocess.run([manager, 'build'], cwd=ROOT / 'frontend', check=True)
    if not (ROOT / 'frontend/dist/index.html').is_file():
        raise ValueError('Build frontend assets first; --no-build requires frontend/dist/index.html')
    family = socket.AF_INET6 if ':' in settings.bind else socket.AF_INET
    with socket.socket(family, socket.SOCK_STREAM) as reservation:
        reservation.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        reservation.bind((settings.bind, settings.port))
    host = f'[{settings.bind}]' if ':' in settings.bind else settings.bind
    url = f'http://{host}:{settings.port}'
    env = {**os.environ, 'MONITORING_MODE': 'demo', 'PYTHONDONTWRITEBYTECODE': '1',
           'PYTHONPATH': str(ROOT / 'backend')}
    log_path = ROOT / 'var/monitoring.log'
    with log_path.open('ab') as log:
        child = subprocess.Popen([sys.executable, '-m', 'monitoring'], cwd=ROOT,
                                 env=env, stdout=log, stderr=log, stdin=subprocess.DEVNULL,
                                 start_new_session=True)
    identity = {'pid': child.pid, 'start_ticks': start_ticks(child.pid), 'url': url}
    try:
        # Explicitly bypass ambient HTTP proxies for the loopback readiness request.
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        for _ in range(60):
            if child.poll() is not None:
                raise RuntimeError('Monitoring exited during startup; inspect var/monitoring.log')
            try:
                with opener.open(url + '/api/monitoring/v1/health', timeout=0.5) as response:
                    body = json.load(response)
                if body.get('data', {}).get('service') == 'monitoring-lab' and body.get('mode') == 'demo':
                    RECORD.write_text(json.dumps(identity) + '\n')
                    print(f'Monitoring Lab started: {url} (demo; collectors disabled)')
                    return
            except (OSError, ValueError, urllib.error.URLError):
                pass
            time.sleep(0.1)
        raise RuntimeError('Monitoring readiness timed out; inspect var/monitoring.log')
    except BaseException:
        if child.poll() is None:
            child.terminate()
            child.wait(timeout=6)
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('start', 'stop'))
    parser.add_argument('--no-build', action='store_true', help='Use existing frontend build')
    args = parser.parse_args()
    try:
        with operation_lock():
            start(args.no_build) if args.action == 'start' else stop()
    except (ValueError, RuntimeError, OSError, subprocess.SubprocessError) as error:
        print(f'Monitoring Lab: {error}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

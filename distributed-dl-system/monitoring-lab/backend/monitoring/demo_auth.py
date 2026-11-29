"""Synthetic identities only. No existing accounts, credentials or live sign-in."""
from collections import deque
from functools import wraps
import os
import secrets
import stat
import time

from flask import current_app, request, session

from .responses import ApiError, success

IDENTITIES = {
    'demo-student': {'id': 'demo-student', 'role': 'student', 'owner': 'demo-student', 'name': 'Demo student'},
    'demo-admin': {'id': 'demo-admin', 'role': 'admin', 'owner': 'demo-admin', 'name': 'Demo administrator'},
    'demo-peer': {'id': 'demo-peer', 'role': 'student', 'owner': 'demo-peer', 'name': 'Demo peer'},
}


def session_key(settings):
    path = settings.database.with_suffix('.session.key')
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    except FileExistsError:
        pass
    else:
        with os.fdopen(fd, 'w') as stream:
            stream.write(secrets.token_hex(32))
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd) as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or stat.S_IMODE(info.st_mode) != 0o600:
            raise ValueError('Monitoring session key must be a private regular file')
        key = stream.read(129).strip()
    if len(key) != 64 or any(c not in '0123456789abcdef' for c in key):
        raise ValueError('Invalid monitoring session key')
    return key


def require_demo():
    if current_app.config['MONITORING_SETTINGS'].mode not in ('demo','hybrid'):
        raise ApiError(503, 'SOURCE_UNAVAILABLE', 'Demo data is disabled in live mode. Use the separately authorized live API for actual node/NFS data.')


def principal():
    require_demo()
    if session.get('mode') != current_app.config['MONITORING_SETTINGS'].mode or session.get('identity') not in IDENTITIES:
        raise ApiError(401, 'AUTHENTICATION_REQUIRED', 'Initialize a demo session first.')
    return IDENTITIES[session['identity']]


def demo_required(function):
    @wraps(function)
    def wrapped(*args, **kwargs):
        principal()
        return function(*args, **kwargs)
    return wrapped


def csrf_check():
    expected = session.get('csrf')
    if not expected or not secrets.compare_digest(expected.encode(), request.headers.get('X-CSRF-Token', '').encode()):
        raise ApiError(403, 'CSRF_REQUIRED', 'Refresh the demo session before changing identity.')


def bootstrap():
    if current_app.config['MONITORING_SETTINGS'].mode not in ('demo','hybrid'):
        return success({'principal': None, 'csrf': None, 'demo_identities': []})
    if session.get('mode') != current_app.config['MONITORING_SETTINGS'].mode or session.get('identity') not in IDENTITIES:
        session.clear()
        session.update(identity='demo-student', mode=current_app.config['MONITORING_SETTINGS'].mode, csrf=secrets.token_hex(24))
        session.permanent = True
    return success({'principal': principal(), 'csrf': session['csrf'],
                    'demo_identities': list(IDENTITIES.values())})


def login():
    require_demo()
    csrf_check()
    attempts = current_app.extensions.setdefault('demo_login_attempts', deque(maxlen=10))
    now = time.monotonic()
    if len(attempts) == 10 and now - attempts[0] < 60:
        raise ApiError(429, 'RATE_LIMITED', 'Too many demo identity changes; wait one minute.')
    attempts.append(now)
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or set(data) != {'identity'} or not isinstance(data['identity'], str) or data['identity'] not in IDENTITIES:
        raise ApiError(400, 'BAD_REQUEST', 'Choose a named synthetic demo identity.')
    session.clear()
    session.update(identity=data['identity'], mode=current_app.config['MONITORING_SETTINGS'].mode, csrf=secrets.token_hex(24))
    session.permanent = True
    return success({'principal': principal(), 'csrf': session['csrf']})


def logout():
    principal()
    csrf_check()
    session.clear()
    return success({'ok': True})

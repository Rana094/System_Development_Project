"""Manual power-button recovery, never automatic power cycling or job restart."""
from concurrent.futures import ThreadPoolExecutor
import logging
import threading
import time
import uuid

import requests

from power_config import load_settings, IDENTIFIER
from power_repository import ACTIVE, PowerRecoveryRepository
from power_transport import MockPowerTransport, MQTTTransport, utc, epoch

LOG = logging.getLogger(__name__)


class PowerError(ValueError):
    def __init__(self, message, code=409):
        super().__init__(message)
        self.code = code


def probe_node(node):
    """Reuse the registered agent's existing health/resources contract, with no redirects."""
    answers, failures = {}, 0
    with requests.Session() as client:
        client.trust_env = False
        for endpoint in ('health', 'resources'):
            try:
                response = client.get(f"http://{node['ip']}:{node['port']}/{endpoint}",
                                      timeout=1.5, allow_redirects=False)
                response.raise_for_status()
                answers[endpoint] = response.json()
            except (requests.ConnectionError, requests.Timeout):
                failures += 1
            except (requests.RequestException, ValueError):
                pass
    health, resources = answers.get('health'), answers.get('resources')
    valid = (isinstance(health, dict) and health.get('node') == node['id'] and health.get('status') == 'ONLINE'
             and isinstance(resources, dict) and resources.get('node') == node['id']
             and resources.get('status') == 'ONLINE' and isinstance(resources.get('cpu'), dict)
             and isinstance(resources.get('memory'), dict))
    return dict(status='ONLINE' if valid else 'OFFLINE' if failures == 2 else 'UNKNOWN',
                healthy=bool(valid), current_job=resources.get('current_job') if valid else None)


class PowerRecoveryManager:
    def __init__(self, db_path, nodes, *, settings=None, transport=None, probe=probe_node, clock=time.time):
        self.repo = PowerRecoveryRepository(db_path)
        self.settings, self.nodes, self.probe, self.clock = settings or load_settings(), nodes, probe, clock
        self.lock, self.stop_event = threading.RLock(), threading.Event()
        self.transport = transport or (MockPowerTransport(self.settings, clock) if self.settings.mode == 'mock'
                                       else MQTTTransport(self.settings))
        if self.transport.simulated != (self.settings.mode == 'mock'):
            raise ValueError('Power transport and configured mode differ')
        self.snapshots = {}
        self.thread = None
        self._sync_devices()
        # Never replay an ambiguous command after a portal restart. Only already
        # reported pulses may continue read-only worker recovery monitoring.
        with self.repo.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            for row in db.execute('SELECT * FROM power_recovery_requests WHERE status IN (' + ','.join('?' * len(ACTIVE)) + ')', ACTIVE).fetchall():
                if row['status'] != 'WAITING_FOR_NODE' or row['mode'] != self.settings.mode:
                    self.repo.transition(db, row['id'], 'FAILED', clock(), completed_at=clock(),
                                         error_message='Portal restarted; command outcome uncertain. No pulse was retried.')
            db.execute("UPDATE power_devices SET last_connection_status='UNKNOWN',last_heartbeat_at=NULL WHERE mode='mqtt'")
        self.transport.start(self.receive, self.disconnected)

    def _registry(self):
        nodes = list(self.nodes())
        ids = [n['id'] for n in nodes]
        if len(ids) != len(set(ids)) or any(not IDENTIFIER.fullmatch(n) for n in ids):
            raise ValueError('Invalid worker registry')
        return {n['id']: n for n in nodes}

    def _sync_devices(self):
        now = self.clock()
        with self.repo.connect() as db:
            for node in self._registry():
                device = self.settings.device(node)
                if not device:
                    continue
                db.execute('''INSERT INTO power_devices(node_id,mode,device_id,enabled,created_at,updated_at)
                    VALUES(?,?,?,?,?,?) ON CONFLICT(node_id,mode) DO UPDATE SET
                    device_id=excluded.device_id,enabled=excluded.enabled,updated_at=excluded.updated_at''',
                           (node, self.settings.mode, device['device_id'], int(device.get('enabled', True)), now, now))

    def _observe(self, node):
        try:
            snapshot = self.probe(node)
        except Exception:
            snapshot = dict(status='UNKNOWN', healthy=False, current_job=None)
        if snapshot.get('status') not in ('ONLINE', 'OFFLINE', 'UNKNOWN'):
            snapshot = dict(status='UNKNOWN', healthy=False, current_job=None)
        snapshot = {**snapshot, 'observed_at': self.clock()}
        if snapshot.get('healthy') and snapshot['status'] == 'ONLINE':
            with self.repo.connect() as db:
                db.execute('''INSERT INTO power_node_observations VALUES(?,?) ON CONFLICT(node_id)
                    DO UPDATE SET last_heartbeat_at=excluded.last_heartbeat_at''', (node['id'], self.clock()))
        self.snapshots[node['id']] = snapshot
        return snapshot

    def _device(self, node_id):
        config = self.settings.device(node_id)
        if not config or not config.get('enabled', True):
            return dict(status='NOT_CONFIGURED', device_id=None, last_heartbeat_at=None)
        if self.settings.mode == 'mock':
            connected = config.get('scenario', 'pulse') != 'disconnected'
            return dict(status='CONNECTED' if connected else 'DISCONNECTED', device_id=config['device_id'],
                        last_heartbeat_at=self.clock() if connected else None,
                        boot_id='mock-boot', session_id='mock-session')
        found = self.repo.query('SELECT * FROM power_devices WHERE node_id=? AND mode=?', (node_id, self.settings.mode))
        row = found[0] if found else {}
        seen = row.get('last_heartbeat_at')
        fresh = seen is not None and 0 <= self.clock() - seen <= self.settings.heartbeat_ttl
        status = 'CONNECTED' if self.transport.connected and fresh and row.get('last_connection_status') == 'CONNECTED' else (
            'UNKNOWN' if row.get('last_connection_status') == 'UNKNOWN' and self.transport.connected else 'DISCONNECTED')
        return dict(status=status, device_id=config['device_id'], last_heartbeat_at=seen,
                    boot_id=row.get('boot_id'), session_id=row.get('session_id'))

    def overview(self):
        with self.lock:
            registry = self._registry()
            missing = [n for n in registry.values() if n['id'] not in self.snapshots or
                       self.clock() - self.snapshots[n['id']]['observed_at'] > 5]
            with ThreadPoolExecutor(max_workers=8) as pool:
                list(pool.map(self._observe, missing))
            # Retain the controller's active assignment when an agent cannot
            # report it. Do not display a completed agent job as currently assigned.
            assignments = {}
            if self.repo.query("SELECT 1 FROM sqlite_master WHERE type='table' AND name='resource_reservations'"):
                assignments = {r['node_id']: r['job_id'] for r in self.repo.query('''
                    SELECT r.node_id,r.job_id FROM resource_reservations r JOIN jobs j ON j.job_id=r.job_id
                    WHERE j.status IN ('SCHEDULED','RUNNING','CANCELLING')''')}
            nodes = []
            for node_id, node in registry.items():
                observation = self.snapshots[node_id]
                device = self._device(node_id)
                history = self.repo.query('SELECT id FROM power_recovery_requests WHERE node_id=? ORDER BY requested_at DESC LIMIT 1', (node_id,))
                last = self.repo.request(history[0]['id']) if history else None
                seen = self.repo.query('SELECT last_heartbeat_at FROM power_node_observations WHERE node_id=?', (node_id,))
                active = last is not None and last['status'] in ACTIVE
                remaining = max(0, self.settings.cooldown - (self.clock() - last['requested_at'])) if last else 0
                reason = ('Worker is online; power button blocked' if observation['status'] == 'ONLINE' else
                          'Worker status unknown; power button blocked' if observation['status'] != 'OFFLINE' else
                          'ESP32 is not connected' if device['status'] != 'CONNECTED' else
                          'Recovery is already in progress' if active else
                          'Node cooldown is active' if remaining else None)
                job = observation.get('current_job')
                reported_job = (job.get('job_id') if isinstance(job, dict) and
                                job.get('status') in ('RUNNING', 'SCHEDULED', 'CANCELLING') else None)
                # Privileged endpoint only; never return worker attempt tokens or credentials.
                nodes.append(dict(id=node_id, ip=node.get('ip'), agent_status=observation['status'],
                                  last_node_heartbeat=seen[0]['last_heartbeat_at'] if seen else None,
                                  observed_at=observation['observed_at'], esp32=device, physical_power_state='UNKNOWN',
                                  current_job=assignments.get(node_id) or reported_job,
                                  last_recovery=last, can_wake=reason is None, blocked_reason=reason,
                                  cooldown_remaining=remaining))
            return dict(mode=self.settings.mode, simulated=self.settings.mode == 'mock', nodes=nodes,
                        timestamp=self.clock(), pulse_ms=self.settings.pulse_ms)

    def wake(self, node_id, owner, payload):
        if (not isinstance(payload, dict) or set(payload) != {'confirmed_shutdown', 'expected_mode'}
                or payload['confirmed_shutdown'] is not True):
            raise PowerError('Confirm independently that this Pi is shut down before requesting a pulse', 400)
        if payload['expected_mode'] != self.settings.mode:
            raise PowerError('Power mode changed. Refresh and review a new confirmation before continuing')
        with self.lock:
            registry = self._registry()
            if node_id not in registry:
                raise PowerError('Worker not found', 404)
            health = self._observe(registry[node_id])  # Fresh check, never trust browser state.
            if health['status'] != 'OFFLINE':
                raise PowerError('Power button blocked: worker is online or its status is unknown')
            device = self._device(node_id)
            if device['status'] != 'CONNECTED':
                raise PowerError('Power button blocked: ESP32 is not connected')
            now, request_id = self.clock(), str(uuid.uuid4())
            expires = now + self.settings.command_ttl
            with self.repo.connect() as db:
                db.execute('BEGIN IMMEDIATE')
                active = db.execute('SELECT 1 FROM power_recovery_requests WHERE node_id=? AND status IN (' + ','.join('?' * len(ACTIVE)) + ')', (node_id, *ACTIVE)).fetchone()
                if active:
                    raise PowerError('Recovery is already in progress')
                last = db.execute('SELECT requested_at FROM power_recovery_requests WHERE node_id=? ORDER BY requested_at DESC LIMIT 1', (node_id,)).fetchone()
                if last and now - last[0] < self.settings.cooldown:
                    raise PowerError('Node cooldown is active', 429)
                count = db.execute('SELECT count(*) FROM power_recovery_requests WHERE requested_by=? AND requested_at>?', (owner, now - 60)).fetchone()[0]
                if count >= 5:
                    raise PowerError('Power request rate limit reached; wait one minute', 429)
                db.execute('''INSERT INTO power_recovery_requests
                    (id,node_id,device_id,mode,requested_by,requested_at,status,expires_at,boot_id,session_id,confirmation_source)
                    VALUES(?,?,?,?,?,?,'REQUESTED',?,?,?,'admin_independent_shutdown_check')''',
                           (request_id, node_id, device['device_id'], self.settings.mode, owner, now, expires,
                            device.get('boot_id'), device.get('session_id')))
                db.execute('INSERT INTO power_recovery_events(request_id,status,recorded_at) VALUES(?,?,?)', (request_id, 'REQUESTED', now))
                self.repo.transition(db, request_id, 'VALIDATED', now)
                # Commit dispatch intent BEFORE network I/O, including synchronous mock callbacks.
                self.repo.transition(db, request_id, 'DISPATCHED', now, command_dispatched_at=now)
            command = dict(request_id=request_id, node_id=node_id, device_id=device['device_id'],
                           action='power_button_pulse', duration_ms=self.settings.pulse_ms,
                           issued_at=utc(now), expires_at=utc(expires), boot_id=device.get('boot_id'),
                           session_id=device.get('session_id'))
            try:
                if self.clock() >= expires or self._device(node_id)['status'] != 'CONNECTED':
                    raise ConnectionError('Dispatch expired or device disconnected')
                self.transport.publish(node_id, command)
            except Exception:
                with self.repo.connect() as db:
                    self.repo.transition(db, request_id, 'FAILED', self.clock(), completed_at=self.clock(),
                                         error_message='Dispatch failed or outcome uncertain. No automatic retry; inspect the Pi before another request.')
            return self.repo.request(request_id)

    def disconnected(self):
        with self.lock, self.repo.connect() as db:
            db.execute("UPDATE power_devices SET last_connection_status='DISCONNECTED',last_heartbeat_at=NULL WHERE mode='mqtt'")

    def receive(self, node_id, kind, data, retained=False):
        with self.lock:
            if retained or not isinstance(data, dict) or node_id not in self._registry():
                return
            config = self.settings.device(node_id)
            if not config or not config.get('enabled', True) or data.get('device_id') != config['device_id'] or data.get('node_id') != node_id:
                return
            now = self.clock()
            if kind == 'availability':
                # The broker-generated Last Will has no current timestamp. It may
                # only remove availability, never grant permission to send a pulse.
                if data.get('status') == 'offline':
                    with self.repo.connect() as db:
                        db.execute("UPDATE power_devices SET last_connection_status='DISCONNECTED' WHERE node_id=? AND mode=?", (node_id, self.settings.mode))
                return
            try:
                sent = epoch(data['timestamp'])
                if not now - self.settings.heartbeat_ttl <= sent <= now + 2:
                    return
            except (KeyError, ValueError, TypeError, OverflowError):
                return
            if kind == 'heartbeat':
                if data.get('clock_synced') is not True or any(not isinstance(data.get(k), str) or not IDENTIFIER.fullmatch(data[k]) for k in ('boot_id', 'session_id')):
                    return
                with self.repo.connect() as db:
                    row = db.execute('SELECT last_heartbeat_at FROM power_devices WHERE node_id=? AND mode=?', (node_id, self.settings.mode)).fetchone()
                    if row is None or (row[0] is not None and sent <= row[0]):
                        return
                    db.execute('''UPDATE power_devices SET last_heartbeat_at=?,last_connection_status='CONNECTED',boot_id=?,session_id=?,updated_at=?
                                  WHERE node_id=? AND mode=?''', (sent, data['boot_id'], data['session_id'], now, node_id, self.settings.mode))
                return
            if kind != 'ack' or not isinstance(data.get('request_id'), str):
                return
            with self.repo.connect() as db:
                db.execute('BEGIN IMMEDIATE')
                row = db.execute('SELECT * FROM power_recovery_requests WHERE id=?', (data['request_id'],)).fetchone()
                if (not row or row['node_id'] != node_id or row['device_id'] != data['device_id']
                        or row['mode'] != self.settings.mode or row['status'] not in ('DISPATCHED', 'DEVICE_ACKNOWLEDGED')
                        or row['boot_id'] != data.get('boot_id') or row['session_id'] != data.get('session_id')
                        or sent < row['command_dispatched_at'] or sent > row['expires_at'] + 1
                        or now - row['command_dispatched_at'] > self.settings.ack_timeout):
                    return
                status, request_id = data.get('status'), row['id']
                if status == 'rejected':
                    self.repo.transition(db, request_id, 'FAILED', now, completed_at=now, error_message='ESP32 rejected the command; no retry was issued')
                elif status in ('accepted', 'pulse_executed'):
                    if row['status'] == 'DISPATCHED':
                        self.repo.transition(db, request_id, 'DEVICE_ACKNOWLEDGED', now, device_acknowledged_at=now)
                    if status == 'pulse_executed':
                        self.repo.transition(db, request_id, 'PULSE_REPORTED', now, pulse_reported_at=now)
                        self.repo.transition(db, request_id, 'WAITING_FOR_NODE', now)

    def tick(self):
        with self.lock:
            self.transport.tick()
            now = self.clock()
            registry = self._registry()
            active = self.repo.query('SELECT * FROM power_recovery_requests WHERE status IN (' + ','.join('?' * len(ACTIVE)) + ')', ACTIVE)
            for row in active:
                status, fields = None, {}
                if row['mode'] != self.settings.mode or row['node_id'] not in registry:
                    status, fields = 'FAILED', dict(error_message='Power configuration changed; request will not be retried')
                elif row['status'] in ('DISPATCHED', 'DEVICE_ACKNOWLEDGED'):
                    if now - row['command_dispatched_at'] > self.settings.ack_timeout:
                        status, fields = 'TIMED_OUT', dict(error_message='No relay pulse receipt; hardware outcome unknown. No retry was issued.')
                elif row['status'] == 'WAITING_FOR_NODE':
                    snapshot = self._observe(registry[row['node_id']])
                    if snapshot.get('healthy') and snapshot['status'] == 'ONLINE':
                        status, fields = 'RECOVERED', dict(worker_recovered_at=now)
                    elif now - row['pulse_reported_at'] > self.settings.recovery_timeout:
                        status, fields = 'TIMED_OUT', dict(error_message='Worker did not pass health and resources checks before the recovery deadline')
                    elif self.settings.mode == 'mock' and self.settings.device(row['node_id']).get('scenario') == 'recover':
                        # A simulation result is deliberately distinct from verified recovery.
                        status = 'SIMULATED_RECOVERY'
                if status:
                    with self.repo.connect() as db:
                        db.execute('BEGIN IMMEDIATE')
                        current = db.execute('SELECT status FROM power_recovery_requests WHERE id=?', (row['id'],)).fetchone()
                        if current and current[0] == row['status']:
                            self.repo.transition(db, row['id'], status, now, completed_at=now, **fields)

    def start(self):
        if self.thread:
            return
        def monitor():
            while not self.stop_event.wait(1):
                try:
                    self.tick()
                except Exception:
                    LOG.exception('Power recovery monitor failed; no commands retried')
        self.thread = threading.Thread(target=monitor, name='power-recovery-monitor', daemon=True)
        self.thread.start()

    def close(self):
        self.stop_event.set()
        if self.thread:
            self.thread.join(timeout=5)
        self.transport.close()

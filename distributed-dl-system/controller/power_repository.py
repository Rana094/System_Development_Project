"""Additive SQLite migration and transactional recovery audit, isolated from jobs."""
from contextlib import contextmanager
import sqlite3

ACTIVE = ('REQUESTED', 'VALIDATED', 'DISPATCHED', 'DEVICE_ACKNOWLEDGED',
          'PULSE_REPORTED', 'WAITING_FOR_NODE')


class PowerRecoveryRepository:
    def __init__(self, path):
        self.path = str(path)
        with self.connect() as db:
            db.executescript('''
                BEGIN IMMEDIATE;
                CREATE TABLE IF NOT EXISTS power_schema_versions (
                    version INTEGER PRIMARY KEY, applied_at REAL NOT NULL);
                CREATE TABLE IF NOT EXISTS power_devices (
                    node_id TEXT NOT NULL, mode TEXT NOT NULL, device_id TEXT NOT NULL,
                    device_type TEXT NOT NULL DEFAULT 'ESP32-S3', enabled INTEGER NOT NULL,
                    last_heartbeat_at REAL, last_connection_status TEXT NOT NULL DEFAULT 'UNKNOWN',
                    boot_id TEXT, session_id TEXT, created_at REAL NOT NULL, updated_at REAL NOT NULL,
                    PRIMARY KEY(node_id,mode), UNIQUE(device_id,mode));
                CREATE TABLE IF NOT EXISTS power_node_observations (
                    node_id TEXT PRIMARY KEY, last_heartbeat_at REAL);
                CREATE TABLE IF NOT EXISTS power_recovery_requests (
                    id TEXT PRIMARY KEY, node_id TEXT NOT NULL, device_id TEXT NOT NULL,
                    mode TEXT NOT NULL, requested_by TEXT NOT NULL, requested_at REAL NOT NULL,
                    action TEXT NOT NULL DEFAULT 'power_button_pulse', status TEXT NOT NULL,
                    expires_at REAL NOT NULL, boot_id TEXT, session_id TEXT,
                    confirmation_source TEXT NOT NULL, command_dispatched_at REAL,
                    device_acknowledged_at REAL, pulse_reported_at REAL,
                    worker_recovered_at REAL, completed_at REAL, error_message TEXT);
                CREATE UNIQUE INDEX IF NOT EXISTS power_one_active_node
                    ON power_recovery_requests(node_id) WHERE status IN
                    ('REQUESTED','VALIDATED','DISPATCHED','DEVICE_ACKNOWLEDGED','PULSE_REPORTED','WAITING_FOR_NODE');
                CREATE INDEX IF NOT EXISTS power_node_history ON power_recovery_requests(node_id,requested_at DESC);
                CREATE INDEX IF NOT EXISTS power_history ON power_recovery_requests(requested_at DESC,id);
                CREATE TABLE IF NOT EXISTS power_recovery_events (
                    seq INTEGER PRIMARY KEY AUTOINCREMENT, request_id TEXT NOT NULL,
                    status TEXT NOT NULL, recorded_at REAL NOT NULL,
                    FOREIGN KEY(request_id) REFERENCES power_recovery_requests(id));
                CREATE INDEX IF NOT EXISTS power_request_events ON power_recovery_events(request_id,seq);
                INSERT OR IGNORE INTO power_schema_versions VALUES(1,unixepoch());
                COMMIT;
            ''')

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        db.execute('PRAGMA foreign_keys=ON')
        db.execute('PRAGMA synchronous=FULL')
        try:
            with db:
                yield db
        finally:
            db.close()

    def query(self, sql, args=()):
        with self.connect() as db:
            return [dict(r) for r in db.execute(sql, args)]

    def request(self, request_id):
        found = self.query('SELECT * FROM power_recovery_requests WHERE id=?', (request_id,))
        if not found:
            return None
        row = found[0]
        row['events'] = self.query('SELECT status,recorded_at FROM power_recovery_events WHERE request_id=? ORDER BY seq', (request_id,))
        row['recovery_duration'] = (row['worker_recovered_at'] - row['pulse_reported_at']
                                    if row['worker_recovered_at'] and row['pulse_reported_at'] else None)
        row['simulated'] = row['mode'] == 'mock'
        return row

    @staticmethod
    def transition(db, request_id, status, now, **fields):
        allowed = {'command_dispatched_at', 'device_acknowledged_at', 'pulse_reported_at',
                   'worker_recovered_at', 'completed_at', 'error_message'}
        if set(fields) - allowed:
            raise ValueError('Invalid recovery update')
        db.execute('UPDATE power_recovery_requests SET status=?' +
                   ''.join(',' + k + '=?' for k in fields) + ' WHERE id=?',
                   (status, *fields.values(), request_id))
        db.execute('INSERT INTO power_recovery_events(request_id,status,recorded_at) VALUES(?,?,?)',
                   (request_id, status, now))

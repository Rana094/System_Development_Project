"""Monitoring-owned schema v2. No original database or transport dependency."""
STATEMENTS=(
'''CREATE TABLE alert_rules (
 id TEXT PRIMARY KEY, metric TEXT NOT NULL UNIQUE, label TEXT NOT NULL, unit TEXT NOT NULL, kind TEXT NOT NULL CHECK(kind IN ('numeric','boolean')),
 warning REAL NOT NULL, critical REAL NOT NULL, hysteresis REAL NOT NULL, duration_seconds INTEGER NOT NULL,
 resolve_seconds INTEGER NOT NULL, enabled INTEGER NOT NULL CHECK(enabled IN (0,1)), revision INTEGER NOT NULL, updated_at REAL NOT NULL)''',
'''CREATE TABLE alerts (
 id INTEGER PRIMARY KEY AUTOINCREMENT, dedup_key TEXT NOT NULL, rule_id TEXT NOT NULL, rule_revision INTEGER NOT NULL,
 source_id TEXT NOT NULL, entity_id TEXT NOT NULL, origin TEXT NOT NULL, severity TEXT NOT NULL CHECK(severity IN ('warning','critical')),
 status TEXT NOT NULL CHECK(status IN ('active','resolved')), started_at REAL NOT NULL, opened_at REAL NOT NULL,
 last_seen_at REAL NOT NULL, last_value REAL NOT NULL, sample_count INTEGER NOT NULL DEFAULT 1,
 resolved_at REAL, resolution_reason TEXT, acknowledged_at REAL, acknowledged_by TEXT)''',
'''CREATE UNIQUE INDEX one_active_alert ON alerts(dedup_key) WHERE status='active' ''',
'''CREATE TABLE alert_states (
 dedup_key TEXT PRIMARY KEY, rule_id TEXT NOT NULL, source_id TEXT NOT NULL, entity_id TEXT NOT NULL, origin TEXT NOT NULL,
 active_alert_id INTEGER, pending_target TEXT, pending_since REAL, last_sample_at REAL, last_sample_id TEXT,
 last_epoch TEXT, data_status TEXT NOT NULL DEFAULT 'unknown', latest_value REAL)''',
'''CREATE TABLE alert_events (
 id INTEGER PRIMARY KEY AUTOINCREMENT, alert_id INTEGER NOT NULL, kind TEXT NOT NULL, observed_at REAL NOT NULL,
 actor TEXT, details_json TEXT NOT NULL, FOREIGN KEY(alert_id) REFERENCES alerts(id))''',
'''CREATE TABLE demo_clock (id INTEGER PRIMARY KEY CHECK(id=1), simulated_at REAL NOT NULL, steps INTEGER NOT NULL)''',
'''CREATE TABLE demo_nodes (
 node_id TEXT PRIMARY KEY, connectivity TEXT NOT NULL, agent_health TEXT NOT NULL, esp32_status TEXT,
 simulated_power_state TEXT NOT NULL, observed_at REAL NOT NULL)''',
'''CREATE TABLE demo_actions (
 request_id TEXT PRIMARY KEY, node_id TEXT NOT NULL, action TEXT NOT NULL, requested_by TEXT NOT NULL,
 simulated_at REAL NOT NULL, received_at REAL NOT NULL, result_json TEXT NOT NULL)''',
'''CREATE TABLE recovery_events (
 id INTEGER PRIMARY KEY AUTOINCREMENT, action_id TEXT, node_id TEXT NOT NULL, job_id TEXT,
 kind TEXT NOT NULL, simulated_at REAL NOT NULL, message TEXT NOT NULL, details_json TEXT NOT NULL)''',
'''CREATE TABLE recovery_attempts (
 id INTEGER PRIMARY KEY AUTOINCREMENT, action_id TEXT NOT NULL UNIQUE, node_id TEXT NOT NULL, job_id TEXT NOT NULL,
 from_worker TEXT NOT NULL, to_worker TEXT NOT NULL, checkpoint_step INTEGER NOT NULL, status TEXT NOT NULL,
 simulated_at REAL NOT NULL)''',
'''CREATE INDEX alert_events_instance_time ON alert_events(alert_id,observed_at,id)''',
)
TABLES={'alert_rules','alerts','alert_states','alert_events','demo_clock','demo_nodes','demo_actions','recovery_events','recovery_attempts'}
RULES=(
 ('cpu','node.cpu.utilization','CPU threshold','percent','numeric',80,95,5,20,20),
 ('ram','node.memory.utilization','RAM threshold','percent','numeric',80,95,5,20,20),
 ('temperature','node.temperature','Temperature threshold','Celsius','numeric',75,85,3,20,20),
 ('disk','node.disk.utilization','Disk warning','percent','numeric',85,95,5,20,20),
 ('worker_offline','node.offline','Worker offline','boolean','boolean',1,1,0,10,20),
 ('nfs_unavailable','nfs.mount.unavailable','NFS mount unavailable','boolean','boolean',1,1,0,10,20),
 ('collector_failure','collector.failure','Collector failure','boolean','boolean',1,1,0,10,20),
 ('cache','cache.occupancy','Application cache occupancy','percent','numeric',80,95,5,20,20),
)


def seed(db,mode):
    # Zero timestamp is a stable configuration version, not a telemetry observation.
    for rule in RULES:db.execute('INSERT INTO alert_rules VALUES (?,?,?,?,?,?,?,?,?,?,1,1,0)',rule)
    if mode!='demo':return
    # Simulation clock receives an explicit server time only on first evaluation/action.
    for worker,connection,health,esp,power in (
        ('pi01','online','healthy','connected','on'),('pi02','online','unhealthy',None,'unknown'),('pi03','offline','unreachable','disconnected','unknown')):
        db.execute('INSERT INTO demo_nodes VALUES (?,?,?,?,?,0)',(worker,connection,health,esp,power))

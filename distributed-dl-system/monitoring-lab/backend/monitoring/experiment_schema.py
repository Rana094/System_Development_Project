"""Permanent v3 schema; immutable monitoring-owned experiment records."""
STATEMENTS = ('''CREATE TABLE experiments (
    id TEXT PRIMARY KEY, owner TEXT NOT NULL, run_key TEXT NOT NULL,
    origin TEXT NOT NULL CHECK(origin IN ('simulated','user_reported')),
    created_at TEXT NOT NULL, record_json TEXT NOT NULL,
    UNIQUE(owner,run_key))''',
    'CREATE INDEX experiments_owner ON experiments(owner,origin)')
TABLES = {'experiments'}

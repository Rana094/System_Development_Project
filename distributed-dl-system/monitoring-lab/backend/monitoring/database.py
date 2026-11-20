"""Versioned, transactional initialization of monitoring-owned SQLite only."""
from contextlib import closing
import hashlib
import sqlite3
from .operations_schema import STATEMENTS,TABLES,seed
from .experiment_schema import STATEMENTS as EXP_STATEMENTS, TABLES as EXP_TABLES
from .experiments import seed as seed_experiments

MIGRATION = 'CREATE TABLE app_metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL)'
CHECKSUM = hashlib.sha256(MIGRATION.encode()).hexdigest()  # Permanent v1 checksum.
V2_CHECKSUM=hashlib.sha256('\n'.join(STATEMENTS).encode()).hexdigest()
V3_CHECKSUM=hashlib.sha256('\n'.join(EXP_STATEMENTS).encode()).hexdigest()


def initialize_database(settings):
    settings.database.parent.mkdir(parents=True,exist_ok=True)
    with closing(sqlite3.connect(settings.database,timeout=3)) as db,db:
        db.execute('BEGIN IMMEDIATE')
        tables={row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if tables-{'schema_migrations','app_metadata','sqlite_sequence',*TABLES,*EXP_TABLES}:raise ValueError('Refusing an unrecognized monitoring database')
        if not tables:
            db.execute('''CREATE TABLE schema_migrations (
                version INTEGER PRIMARY KEY,checksum TEXT NOT NULL,
                applied_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')))''')
            db.execute(MIGRATION);db.execute('INSERT INTO schema_migrations(version,checksum) VALUES (1,?)',(CHECKSUM,))
            db.execute('INSERT INTO app_metadata VALUES (?,?)',('mode',settings.mode))
            tables={'schema_migrations','app_metadata'}
        if not {'schema_migrations','app_metadata'}<=tables:raise ValueError('Refusing an unrecognized monitoring database')
        versions=db.execute('SELECT version,checksum FROM schema_migrations ORDER BY version').fetchall()
        if versions not in ([(1,CHECKSUM)],[(1,CHECKSUM),(2,V2_CHECKSUM)],[(1,CHECKSUM),(2,V2_CHECKSUM),(3,V3_CHECKSUM)]):raise ValueError('Unsupported monitoring database schema or migration checksum')
        if db.execute("SELECT value FROM app_metadata WHERE key='mode'").fetchone()!=(settings.mode,):raise ValueError('Monitoring database belongs to another mode')
        if len(versions)==1:
            if tables-{'schema_migrations','app_metadata'} or any(row[0] not in {'schema_migrations','app_metadata'} for row in db.execute("SELECT name FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'")):raise ValueError('Refusing an unrecognized monitoring database')
            for statement in STATEMENTS:db.execute(statement)
            seed(db,settings.mode);db.execute('INSERT INTO schema_migrations(version,checksum) VALUES (2,?)',(V2_CHECKSUM,))
        else:
            expected_tables={'schema_migrations','app_metadata','sqlite_sequence',*TABLES}
            if len(versions)==3:expected_tables.update(EXP_TABLES)
            if tables!=expected_tables:raise ValueError('Unsupported monitoring database table set')
            expected=dict(sqlite_schema_reference(include_experiments=len(versions)==3))
            objects={row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'")}
            if objects-{'schema_migrations','app_metadata',*expected}:raise ValueError('Unsupported monitoring database objects')
            actual={row[0]:row[1] for row in db.execute("SELECT name,sql FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'") if row[0] in expected}
            if actual!=expected:raise ValueError('Unsupported monitoring database object schema')
        if len(versions)<3:
            for statement in EXP_STATEMENTS:db.execute(statement)
            seed_experiments(db,settings.mode)
            db.execute('INSERT INTO schema_migrations(version,checksum) VALUES (3,?)',(V3_CHECKSUM,))


def sqlite_schema_reference(include_experiments=False):
    # In-memory only, verifies v2 columns/constraints/index definitions without repair.
    with closing(sqlite3.connect(':memory:')) as db:
        for statement in (*STATEMENTS,*(EXP_STATEMENTS if include_experiments else ())):db.execute(statement)
        return db.execute("SELECT name,sql FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'").fetchall()


def schema_version(settings):
    with closing(sqlite3.connect(settings.database.as_uri()+'?mode=ro',uri=True)) as db:
        return db.execute('SELECT MAX(version) FROM schema_migrations').fetchone()[0]

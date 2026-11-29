"""Transactions limited to the already validated monitoring-owned database."""
from contextlib import contextmanager
import json
import sqlite3
from flask import current_app

@contextmanager
def transaction(settings=None,*,readonly=False):
    settings=settings or current_app.config['MONITORING_SETTINGS']
    db=sqlite3.connect(settings.database,timeout=3);db.row_factory=sqlite3.Row
    try:
        db.execute('PRAGMA foreign_keys=ON')
        if readonly:db.execute('PRAGMA query_only=ON')
        db.execute('BEGIN' if readonly else 'BEGIN IMMEDIATE')
        yield db
        db.commit()
    except BaseException:
        db.rollback();raise
    finally:db.close()


def json_text(value):return json.dumps(value,separators=(',',':'),sort_keys=True,allow_nan=False)

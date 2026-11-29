#!/usr/bin/env python3
"""Consistent backup of a recognized MONITORING-OWNED DB; never original sources.

No overwrite/restore/pruning/source export. Run from monitoring-lab; output stays in var.
"""
from contextlib import closing
from pathlib import Path
import argparse
import json
import os
import sqlite3
import sys
import time
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'backend'))
from monitoring.database import CHECKSUM,V2_CHECKSUM,V3_CHECKSUM


def backup(database,output):
    source=(ROOT/Path(database)).resolve();target=(ROOT/Path(output)).resolve()
    if not source.is_relative_to(ROOT/'var') or not target.is_relative_to(ROOT/'var') or source==target or target.suffix!='.sqlite3':raise ValueError('Source/output must be distinct monitoring-lab/var paths; output .sqlite3')
    if not source.is_file() or source.stat().st_nlink!=1:raise ValueError('Source must be an existing non-hardlinked monitoring database')
    target.parent.mkdir(parents=True,exist_ok=True)
    with closing(sqlite3.connect(source.as_uri()+'?mode=ro',uri=True,timeout=3)) as reader:
        reader.execute('PRAGMA query_only=ON')
        versions=reader.execute('SELECT version,checksum FROM schema_migrations ORDER BY version').fetchall()
        if versions!=[(1,CHECKSUM),(2,V2_CHECKSUM),(3,V3_CHECKSUM)]:raise ValueError('Only recognized monitoring schema3 can be backed up')
        mode=reader.execute("SELECT value FROM app_metadata WHERE key='mode'").fetchone()
        if mode not in (('demo',),('live',),('hybrid',)):raise ValueError('Unknown monitoring database mode')
        # Exclusive creation, private permissions, never replace an existing backup.
        fd=os.open(target,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600);os.close(fd)
        with closing(sqlite3.connect(target)) as writer:
            deadline=time.monotonic()+15
            def progress(status,remaining,total):
                if time.monotonic()>deadline:raise TimeoutError('Backup exceeded15seconds; output is incomplete and must not be restored')
            reader.backup(writer,pages=128,progress=progress,sleep=.01)
            if writer.execute('PRAGMA integrity_check').fetchone()!=('ok',):raise ValueError('Backup integrity check failed; do not restore output')
    return dict(status='COMPLETE_VERIFIED',mode=mode[0],schema_version=3,bytes=target.stat().st_size,
                note='Monitoring-owned records only; no volatile live history, session keys or source snapshots included.')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--database',required=True);parser.add_argument('--output',required=True)
    args=parser.parse_args()
    try:print(json.dumps(backup(args.database,args.output)))
    except (ValueError,OSError,sqlite3.Error,TimeoutError):parser.exit(1,'Backup failed:check recognized monitoring paths/output ownership; incomplete output must not be restored. No existing backup overwritten.\n')

if __name__=='__main__':main()

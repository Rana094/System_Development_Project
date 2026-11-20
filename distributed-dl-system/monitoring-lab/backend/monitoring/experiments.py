"""Bounded records, deterministic fixtures and conservative comparison calculations."""
import csv
import io
import json
import math
import re
import statistics
import uuid
from datetime import datetime, timezone

STRATEGIES = ('NFS Only', 'Manual Transfer', 'Hybrid Cache', 'Cache-Aware Scheduling')
METRICS = {'preparation_seconds': ('seconds', 'lower'), 'transfer_bytes': ('bytes', 'lower'),
           'training_samples_per_second': ('samples/second', 'higher'), 'execution_seconds': ('seconds', 'lower')}
TEXT = ('run_key', 'name', 'dataset_id', 'dataset_version', 'cache_condition', 'network_conditions',
        'scheduling_strategy', 'workload', 'comparison_protocol', 'recorded_at', 'origin')
FIELDS = (*TEXT, 'dataset_bytes', 'worker_count', *METRICS)
COHORT = ('origin', 'dataset_id', 'dataset_version', 'dataset_bytes', 'worker_count',
          'network_conditions', 'workload', 'comparison_protocol')
MAX_RECORDS = 100


def now():
    return datetime.now(timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')


def validate(record, *, internal=False):
    if not isinstance(record, dict) or set(record) != set(FIELDS):
        raise ValueError('Each record must contain exactly the documented experiment fields.')
    out = dict(record)
    for key in TEXT:
        value = record[key]
        if not isinstance(value, str) or not value.strip() or len(value) > 200 or any(ord(c) < 32 for c in value):
            raise ValueError(f'{key}: use nonempty text up to200 characters without control characters.')
        out[key] = value.strip()
    if not re.fullmatch(r'[A-Za-z0-9_.-]{1,80}', out['run_key']):
        raise ValueError('run_key: use1–80 letters, digits, dots, underscores or hyphens.')
    if out['origin'] not in (('simulated', 'user_reported') if internal else ('user_reported',)):
        raise ValueError('New/imported records must have origin user_reported; simulation fixtures are backend-owned.')
    if out['scheduling_strategy'] not in STRATEGIES:
        raise ValueError('Choose one of the four documented scheduling strategies.')
    try:
        date = datetime.fromisoformat(out['recorded_at'].replace('Z', '+00:00'))
        if date.tzinfo is None or date.year < 2000: raise ValueError
        out['recorded_at'] = date.astimezone(timezone.utc).isoformat().replace('+00:00', 'Z')
    except (ValueError, OverflowError):
        raise ValueError('recorded_at: use a timestamp with timezone, year2000 or later.') from None
    for key, low, high in (('dataset_bytes', 1, 2**53-1), ('worker_count', 1, 3)):
        if type(record[key]) is not int or not low <= record[key] <= high:
            raise ValueError(f'{key}: use an integer between{low} and{high}.')
    for key in METRICS:
        value = record[key]
        if value is not None and (type(value) not in (int, float) or not math.isfinite(value) or not 0 <= value <= 2**53-1):
            raise ValueError(f'{key}: use a finite nonnegative number or null.')
        if key == 'transfer_bytes' and value is not None and (type(value) is not int):
            raise ValueError('transfer_bytes: use exact integer bytes or null.')
    if out['preparation_seconds'] is not None and out['execution_seconds'] is not None and out['preparation_seconds'] > out['execution_seconds']:
        raise ValueError('Preparation cannot exceed total execution time (which includes preparation).')
    return out


def escape_cell(value):
    # Escape an initial quote too, making formula escaping reversible on re-import.
    return "'" + value if isinstance(value, str) and value[:1] in ("'", '=', '+', '-', '@', '\t', '\r') else value


def csv_text(rows, fields):
    stream = io.StringIO(newline=''); writer = csv.DictWriter(stream, fieldnames=fields)
    writer.writeheader()
    for row in rows: writer.writerow({key: escape_cell(row.get(key)) for key in fields})
    return stream.getvalue()


def parse_import(raw, kind):
    if len(raw) > 65536: raise ValueError('Import exceeds64KiB.')
    try:
        text = raw.decode('utf-8-sig')
        if kind == 'json':
            def unique(pairs):
                result = {}
                for key, value in pairs:
                    if key in result: raise ValueError('Duplicate JSON field.')
                    result[key] = value
                return result
            payload = json.loads(text, object_pairs_hook=unique, parse_constant=lambda _: (_ for _ in ()).throw(ValueError('Non-finite JSON number.')))
            if not isinstance(payload, dict) or set(payload) != {'records'}: raise ValueError('JSON must be {"records":[...]} (export/import format).')
            rows = payload['records']
        elif kind == 'csv':
            reader = csv.DictReader(io.StringIO(text, newline=''), strict=True)
            if reader.fieldnames is None or len(reader.fieldnames) != len(FIELDS) or set(reader.fieldnames) != set(FIELDS):
                raise ValueError('CSV must use the exact documented header fields.')
            rows = []
            for row in reader:
                if len(rows) >= MAX_RECORDS: raise ValueError('Import supports1–100 records.')
                if None in row or any(value is None for value in row.values()): raise ValueError('CSV row width differs from header.')
                for key in TEXT:
                    value = row[key]
                    if len(value) >= 2 and value[0] == "'" and value[1] in "'=+-@\t\r": row[key] = value[1:]
                for key in ('dataset_bytes', 'worker_count', *METRICS):
                    value = row[key]
                    if not value and key in METRICS: row[key] = None
                    elif key in ('dataset_bytes', 'worker_count', 'transfer_bytes'):
                        if not re.fullmatch(r'\d{1,16}', value): raise ValueError(f'{key}: invalid integer.')
                        row[key] = int(value)
                    else: row[key] = float(value)
                rows.append(row)
        else: raise ValueError('Use application/json or text/csv.')
        if not isinstance(rows, list) or not 1 <= len(rows) <= MAX_RECORDS: raise ValueError('Import supports1–100 records.')
        records = [validate(row) for row in rows]
        if len({row['run_key'] for row in records}) != len(records): raise ValueError('Duplicate run_key in import.')
        return records
    except (UnicodeError, json.JSONDecodeError, csv.Error, TypeError, OverflowError, RecursionError) as error:
        raise ValueError('Invalid UTF-8 CSV/JSON import.') from error


def seed(db, mode):
    if mode not in ('demo','hybrid'): return
    for index, strategy in enumerate(STRATEGIES):
        for run in range(3):
            value = dict(run_key=f'sim-{index+1}-{run+1}', name=f'{strategy} · run{run+1}', dataset_id='demo-images',
                         dataset_version='sha256-demo-v1', dataset_bytes=502000000, worker_count=3,
                         cache_condition=('disabled', 'disabled', 'warm verified cache', 'warm verified cache')[index],
                         network_conditions='SIMULATED 1Gbps, no injected loss', scheduling_strategy=strategy,
                         workload='SIMULATED cnn,600 steps, batch32', comparison_protocol='sim-controlled-v1',
                         recorded_at=f'2026-11-18T{10+index:02}:0{run}:00Z', origin='simulated',
                         preparation_seconds=(90,65,18,10)[index]+run*2,
                         transfer_bytes=(1506000000,1506000000,4000000,2000000)[index],
                         training_samples_per_second=(48,50,62,70)[index]+run,
                         execution_seconds=(490,449,328,284)[index]+run*3)
            record = validate(value, internal=True)
            db.execute('INSERT INTO experiments VALUES (?,?,?,?,?,?)',
                       (f'demo-experiment-{index+1}-{run+1}', 'demo-student', record['run_key'], 'simulated', now(), json.dumps(record)))


def insert(db, owner, records):
    # Validate again for manual callers. All-or-nothing uniqueness is enforced in SQL.
    records = [validate(record) for record in records]
    if db.execute('SELECT COUNT(*) FROM experiments WHERE owner=?', (owner,)).fetchone()[0] + len(records) > 1000:
        raise ValueError('Owner record limit1000 reached.')
    ids = []
    for record in records:
        identity = uuid.uuid4().hex; ids.append(identity)
        db.execute('INSERT INTO experiments VALUES (?,?,?,?,?,?)', (identity, owner, record['run_key'], record['origin'], now(), json.dumps(record, allow_nan=False)))
    return ids


def records(db, who, origin=None):
    sql = 'SELECT * FROM experiments WHERE 1=1'; args = []
    if who['role'] != 'admin': sql += ' AND owner=?'; args.append(who['owner'])
    if origin: sql += ' AND origin=?'; args.append(origin)
    # Bounded storage/query; never silently aggregate a truncated cohort.
    rows = db.execute(sql+' ORDER BY created_at,id LIMIT 1001', args).fetchall()
    if len(rows) > 1000: raise ValueError('Narrow the record scope; comparison/export limit1000.')
    return [dict(json.loads(row['record_json']), id=row['id'], owner=row['owner'], created_at=row['created_at']) for row in rows]


def compare(rows, baseline='NFS Only'):
    reasons = []
    if not rows: reasons.append('No records in this scope.')
    if len({tuple(row[key] for key in COHORT) for row in rows}) > 1: reasons.append('Cohort metadata differs; filter by dataset/protocol/workers/network/origin/workload.')
    groups = []
    for strategy in STRATEGIES:
        items = sorted((row for row in rows if row['scheduling_strategy'] == strategy), key=lambda row: (row['recorded_at'], row['run_key']))
        if not items: continue
        conditions = sorted({row['cache_condition'] for row in items})
        if len(conditions) != 1: reasons.append(f'{strategy}: cache conditions differ within strategy.')
        metrics = {}
        for name, (unit, direction) in METRICS.items():
            values = [row[name] for row in items if row[name] is not None]
            metrics[name] = dict(unit=unit, direction=direction, n=len(values), total_runs=len(items),
                                 mean=statistics.mean(values) if values else None,
                                 sample_sd=statistics.stdev(values) if len(values)>1 else None,
                                 improvement_percent=None, improvement_unavailable_reason=None)
        groups.append(dict(strategy=strategy, runs=len(items), cache_conditions=conditions, metrics=metrics,
                           points=[{key:row[key] for key in ('run_key','recorded_at',*METRICS)} for row in items]))
    base = next((row for row in groups if row['strategy']==baseline), None)
    if not base: reasons.append('Baseline strategy is absent.')
    for group in groups:
        for name, value in group['metrics'].items():
            ref = base['metrics'][name] if base else None
            reason = ('; '.join(reasons) if reasons else 'Incomplete metric coverage.' if value['n'] != value['total_runs'] or ref['n'] != ref['total_runs'] else 'Baseline must be positive.' if ref['mean'] is None or ref['mean'] <= 0 else None)
            value['improvement_unavailable_reason'] = reason
            if reason is None:
                sign = 1 if value['direction']=='higher' else -1
                result = sign*(value['mean']-ref['mean'])/ref['mean']*100
                if math.isfinite(result): value['improvement_percent'] = result
                else: value['improvement_unavailable_reason'] = 'Improvement exceeds finite numeric range.'
    return dict(valid=not reasons, reasons=reasons, baseline=baseline, groups=groups,
                note='Ratio of arithmetic means; negative means regression. Per-metric n and sample SD disclosed. Metadata compatibility is not verified experimental control or statistical significance. Cache condition and strategy are treatment variables.')

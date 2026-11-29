"""Owner-scoped experiment mutations and read-only report/export boundaries."""
import hashlib
import json
import sqlite3
from flask import Response, request
from .api import api
from .demo_auth import principal, csrf_check
from .dashboard_api import checked_args
from .responses import ApiError, success
from .operations_store import transaction
from . import experiments as model, reports, demo


def identity(write=False):
    who=principal()  # Live fails before any monitoring/source DB read.
    if write:csrf_check()
    return who


def bad(error):raise ApiError(400,'INVALID_EXPERIMENT',str(error)) from None


def cohort_key(row):
    return hashlib.sha256(json.dumps([row[key] for key in model.COHORT],separators=(',',':')).encode()).hexdigest()[:20]


def selected(db,who):
    origin=request.args.get('origin','simulated')
    if origin not in ('simulated','user_reported'):raise ApiError(400,'BAD_REQUEST','Choose simulated or user_reported origin.')
    rows=model.records(db,who,origin)
    cohort=request.args.get('cohort')
    if cohort and (len(cohort)!=20 or any(c not in '0123456789abcdef' for c in cohort)):raise ApiError(400,'BAD_REQUEST','Invalid cohort identifier.')
    cohorts={}
    for row in rows:
        key=cohort_key(row)
        if key not in cohorts:cohorts[key]=dict(id=key,metadata={field:row[field] for field in model.COHORT},runs=0)
        cohorts[key]['runs']+=1
    if cohort and cohort not in cohorts:raise ApiError(404,'NOT_FOUND','Cohort not found in this scope.')
    return ([row for row in rows if cohort_key(row)==cohort] if cohort else rows),list(cohorts.values())


def baseline():
    value=request.args.get('baseline','NFS Only')
    if value not in model.STRATEGIES:raise ApiError(400,'BAD_REQUEST','Unknown baseline strategy.')
    return value


@api.get('/experiments')
def experiment_list():
    who=identity();checked_args({'origin','cohort','baseline'})
    try:
        with transaction(readonly=True) as db:rows,cohorts=selected(db,who)
    except ValueError as error:bad(error)
    return success(dict(items=rows,cohorts=cohorts,comparison=model.compare(rows,baseline()),strategies=model.STRATEGIES,
                        metric_units={name:unit for name,(unit,_) in model.METRICS.items()},record_fields=model.FIELDS,
                        note='User-reported records are unverified. Simulated fixtures and submissions are separate. No hardware or original project is read.'))


def create_records(records):
    who=identity(True)
    try:
        with transaction() as db:ids=model.insert(db,who['owner'],records)
    except ValueError as error:bad(error)
    except sqlite3.IntegrityError:raise ApiError(409,'DUPLICATE_RUN','A run_key already exists for this owner; no records were imported.') from None
    return success({'created_ids':ids,'count':len(ids),'origin':'user_reported','verification':'unverified'})


@api.post('/experiments')
def experiment_create():
    identity(True);checked_args(set())
    try:record=model.validate(request.get_json(silent=True))
    except ValueError as error:bad(error)
    return create_records([record])


@api.post('/experiments/import')
def experiment_import():
    identity(True);checked_args(set())
    kind={'application/json':'json','text/csv':'csv'}.get(request.mimetype)
    try:records=model.parse_import(request.get_data(),kind)
    except ValueError as error:bad(error)
    return create_records(records)


@api.get('/experiments/export')
def experiment_export():
    who=identity();checked_args({'origin','cohort','format'})
    kind=request.args.get('format','json')
    if kind not in ('json','csv'):raise ApiError(400,'BAD_REQUEST','Choose csv or json.')
    try:
        with transaction(readonly=True) as db:rows,_=selected(db,who)
    except ValueError as error:bad(error)
    canonical=[{key:row[key] for key in model.FIELDS} for row in rows]
    # Simulated fixture exports cannot be imported as submissions without explicit relabeling.
    body=json.dumps({'records':canonical},allow_nan=False) if kind=='json' else model.csv_text(canonical,model.FIELDS)
    return attachment(body,'experiments',kind)


def attachment(body,name,kind):
    response=Response(body,content_type='application/json; charset=utf-8' if kind=='json' else 'text/csv; charset=utf-8')
    response.headers['Content-Disposition']=f'attachment; filename="monitoring-{name}.{kind}"'
    response.headers['X-Monitoring-Provenance']='SIMULATED-DEMO-WORKSPACE; user-reported inputs unverified'
    return response


@api.get('/reports')
def report_catalog():
    who=identity();checked_args(set())
    return success({'items':[{'id':key,'title':value,'watermark':'SIMULATED','scope':'own' if who['role']!='admin' else 'all'}
                             for key,value in reports.KINDS.items() if who['role']=='admin' or key in ('jobs','experiments')],
                    'formats':['csv','json'],'pdf_available':False})


@api.get('/reports/<kind>')
@api.get('/reports/<kind>/export')
def report(kind):
    who=identity()
    if kind not in reports.KINDS:raise ApiError(404,'NOT_FOUND','Unknown report type.')
    if who['role']!='admin' and kind not in ('jobs','experiments'):raise ApiError(403,'ADMIN_REQUIRED','Infrastructure reports require Demo administrator.')
    checked_args({'snapshot_at','origin','cohort','baseline','format'})
    at=demo.snapshot_at(request.args.get('snapshot_at'))
    try:
        with transaction(readonly=True) as db:
            rows,_=selected(db,who) if kind=='experiments' else ([],[])
            data=reports.generate(kind,who,db,at,rows,baseline())
    except ValueError as error:bad(error)
    if request.path.endswith('/export'):
        fmt=request.args.get('format','json')
        if fmt=='json':return attachment(json.dumps(data,allow_nan=False),kind,fmt)
        if fmt!='csv':raise ApiError(400,'BAD_REQUEST','Choose csv or json.')
        rows=[dict(row,watermark=data['watermark'],report_kind=kind,snapshot_at=data['snapshot_at']) for row in data['rows']]
        if not rows:rows=[dict(watermark=data['watermark'],report_kind=kind,snapshot_at=data['snapshot_at'],status='no_recorded_data')]
        return attachment(model.csv_text(rows,('watermark','report_kind','snapshot_at','entity','metric','value','unit','source_id','origin','status','sample_at','note')),kind,fmt)
    return success(data,warnings=['SIMULATED_DEMO_REPORT'])

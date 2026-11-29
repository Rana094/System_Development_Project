"""Admin observations and CSRF-protected local demo/alert mutations. No transports."""
import json
import re
import time
from flask import current_app,request
from .api import api
from .dashboard_api import checked_args
from .demo_auth import principal,csrf_check
from .responses import ApiError,success
from .operations_store import transaction
from .operations_schema import RULES
from . import alert_demo,alert_engine,recovery_demo


def admin(write=False,power=False):
    mode=current_app.config['MONITORING_SETTINGS'].mode
    if power and mode!='demo':raise ApiError(403,'LIVE_CONTROLS_DISABLED','Power and recovery actions are disabled in live mode. No command was sent.')
    if mode=='hybrid':raise ApiError(503,'SOURCE_UNAVAILABLE','Recovery/alerts simulator remains demo-only; no live control is implemented.')
    who=principal()
    if who['role']!='admin':raise ApiError(403,'ADMIN_REQUIRED','Demo administrator access is required for recovery and alerts.')
    if write:csrf_check()
    return who


def body_exact(keys):
    data=request.get_json(silent=True)
    if type(data) is not dict or set(data)!=set(keys):raise ApiError(400,'BAD_REQUEST','Invalid monitoring mutation fields.')
    return data


def integer_arg(key,default,maximum):
    raw=request.args.get(key)
    if raw is None:return default
    if len(raw)>len(str(maximum)) or not raw.isascii() or not raw.isdigit() or not 1<=int(raw)<=maximum:raise ApiError(400,'BAD_REQUEST','Invalid bounded '+key+'.')
    return int(raw)


def rule_document(row):
    return {**dict(row),'enabled':bool(row['enabled'])}


@api.get('/admin/recovery')
def recovery_snapshot():
    admin();checked_args([])
    with transaction(readonly=True) as db:return success(recovery_demo.snapshot(db))


@api.post('/admin/recovery/demo-actions')
def recovery_action():
    who=admin(write=True,power=True);checked_args([])
    data=body_exact(['node_id','action','request_id','expected_mode'])
    if data['expected_mode']!='demo' or data['node_id'] not in recovery_demo.NODES or data['action'] not in recovery_demo.ACTIONS or type(data['request_id']) is not str or not re.fullmatch('[A-Za-z0-9_-]{8,80}',data['request_id']):
        raise ApiError(400,'BAD_REQUEST','Choose an allowlisted SIMULATED action, node and request identity.')
    with transaction() as db:
        result=recovery_demo.action(db,data['node_id'],data['action'],data['request_id'],who['id'])
        if result is None:raise ApiError(409,'CONFLICT','Request identity already belongs to a different simulated action.')
        return success(result,warnings=['SIMULATED_ACTION_ONLY','NO_EXTERNAL_COMMAND'])


@api.get('/admin/alerts/rules')
def alert_rules():
    admin();checked_args([])
    with transaction(readonly=True) as db:return success({'schema_version':1,'origin':'simulated','items':[rule_document(row) for row in db.execute('SELECT * FROM alert_rules ORDER BY id')],
                                             'evaluation_mode':'explicit_simulation_clock','live_sources_available':False,
                                             'scenarios':alert_demo.SCENARIOS,'step_seconds':10,'max_steps':31,
                                             'entities':[*recovery_demo.NODES,'pi03-inputs','collector-demo'],
                                             'clock':recovery_demo.clock(db)})


@api.put('/admin/alerts/rules/<rule_id>')
def alert_rule_update(rule_id):
    who=admin(write=True);checked_args([]);data=request.get_json(silent=True)
    with transaction() as db:
        at=recovery_demo.clock(db)['simulated_at'] or time.time()
        try:result=alert_engine.update_rule(db,rule_id,data,who['id'],at)
        except ValueError as error:raise ApiError(400,'BAD_REQUEST',str(error)) from None
        if result=='not_found':raise ApiError(404,'NOT_FOUND','Alert rule not found.')
        if result=='conflict':raise ApiError(409,'CONFLICT','Alert rule changed. Reload the current revision.')
        return success({'result':result,'rule':rule_document(db.execute('SELECT * FROM alert_rules WHERE id=?',(rule_id,)).fetchone())})


@api.post('/admin/alerts/demo-evaluate')
def alerts_evaluate():
    admin(write=True);checked_args([]);data=body_exact(['scenario','steps'])
    if type(data['scenario']) is not str or data['scenario'] not in alert_demo.SCENARIOS or type(data['steps']) is not int or not 1<=data['steps']<=31:
        raise ApiError(400,'BAD_REQUEST','Use a known demo alert scenario and1–31 simulation steps.')
    with transaction() as db:return success(alert_demo.run(db,data['scenario'],data['steps']),warnings=['SIMULATED_CLOCK_ONLY','NO_LIVE_COLLECTION'])


@api.get('/admin/alerts')
def alerts_list():
    admin();checked_args(['status','severity','rule_id','entity_id','acknowledgment','limit'])
    filters=[];values=[]
    for key,allowed in (('status',{'active','resolved'}),('severity',{'warning','critical'}),('rule_id',{rule[0] for rule in RULES})):
        value=request.args.get(key)
        if value is not None:
            if value not in allowed:raise ApiError(400,'BAD_REQUEST','Unknown alert filter.')
            filters.append('a.'+key+'=?');values.append(value)
    entity=request.args.get('entity_id')
    if entity is not None:
        if entity not in (*recovery_demo.NODES,'pi03-inputs','collector-demo'):raise ApiError(400,'BAD_REQUEST','Unknown alert entity.')
        filters.append('a.entity_id=?');values.append(entity)
    acknowledgment=request.args.get('acknowledgment')
    if acknowledgment is not None:
        if acknowledgment not in ('acknowledged','unacknowledged'):raise ApiError(400,'BAD_REQUEST','Unknown acknowledgment filter.')
        filters.append('a.acknowledged_at IS '+('NOT NULL' if acknowledgment=='acknowledged' else 'NULL'))
    limit=integer_arg('limit',100,200);where=' WHERE '+' AND '.join(filters) if filters else ''
    with transaction(readonly=True) as db:
        count=db.execute('SELECT COUNT(*) FROM alerts a'+where,values).fetchone()[0]
        rows=db.execute('''SELECT a.*,r.label,r.unit,CASE WHEN a.status='active' THEN s.data_status ELSE 'historical' END AS data_status,
            CASE WHEN a.status='active' THEN s.last_sample_at ELSE a.resolved_at END AS last_sample_at,
            CASE WHEN a.status='active' THEN s.latest_value ELSE a.last_value END AS latest_value FROM alerts a
            JOIN alert_rules r ON r.id=a.rule_id LEFT JOIN alert_states s ON s.dedup_key=a.dedup_key'''+where+' ORDER BY a.id DESC LIMIT ?',(*values,limit)).fetchall()
        items=[dict(row) for row in rows]
        for item in items:item.pop('dedup_key')
        counts={'active':db.execute("SELECT COUNT(*) FROM alerts WHERE status='active'").fetchone()[0],
                'resolved':db.execute("SELECT COUNT(*) FROM alerts WHERE status='resolved'").fetchone()[0],
                'unacknowledged':db.execute("SELECT COUNT(*) FROM alerts WHERE status='active' AND acknowledged_at IS NULL").fetchone()[0]}
        pending=[dict(row) for row in db.execute('''SELECT s.rule_id,s.entity_id,s.source_id,s.origin,s.pending_target,s.pending_since,s.last_sample_at,r.label,
            CASE WHEN s.pending_target='resolve' THEN r.resolve_seconds ELSE r.duration_seconds END AS required_seconds
            FROM alert_states s JOIN alert_rules r ON r.id=s.rule_id WHERE s.pending_target IS NOT NULL ORDER BY s.rule_id,s.entity_id LIMIT 100''')]
        return success({'schema_version':1,'origin':'simulated','items':items,'filtered_count':count,'counts':counts,'pending':pending,
                        'clock':recovery_demo.clock(db),'notifications':'Monitoring-local alert lifecycle only; no external delivery.'},partial=count>limit)


@api.post('/admin/alerts/<int:alert_id>/acknowledge')
def alert_acknowledge(alert_id):
    who=admin(write=True);checked_args([]);body_exact([])
    with transaction() as db:
        at=recovery_demo.clock(db)['simulated_at'] or time.time()
        result=alert_engine.acknowledge(db,alert_id,who['id'],at)
        if result=='not_found':raise ApiError(404,'NOT_FOUND','Alert not found.')
        if result=='resolved':raise ApiError(409,'CONFLICT','Only active alerts can be acknowledged.')
        return success({'id':alert_id,'result':result})


@api.get('/admin/alerts/history')
def alert_history():
    admin();checked_args(['alert_id','kind','limit']);limit=integer_arg('limit',100,200)
    filters=[];values=[]
    alert_id=integer_arg('alert_id',None,2147483647)
    if alert_id is not None:filters.append('e.alert_id=?');values.append(alert_id)
    kind=request.args.get('kind')
    if kind is not None:
        if kind not in ('opened','escalated','downgraded','resolved','acknowledged','configuration_superseded'):raise ApiError(400,'BAD_REQUEST','Unknown alert event filter.')
        filters.append('e.kind=?');values.append(kind)
    where=' WHERE '+' AND '.join(filters) if filters else ''
    with transaction(readonly=True) as db:
        rows=db.execute('''SELECT e.*,a.rule_id,a.entity_id,a.source_id,a.origin FROM alert_events e JOIN alerts a ON a.id=e.alert_id'''+where+' ORDER BY e.id DESC LIMIT ?',(*values,limit+1)).fetchall()
        items=[]
        for row in rows[:limit]:
            item=dict(row);item['details']=json.loads(item.pop('details_json'));items.append(item)
        return success({'schema_version':1,'origin':'simulated','items':items,'clock':recovery_demo.clock(db)},partial=len(rows)>limit)

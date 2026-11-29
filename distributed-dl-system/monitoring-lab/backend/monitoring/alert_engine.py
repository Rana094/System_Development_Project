"""Durable alert lifecycle. No collectors, sockets, transports or external writes."""
from dataclasses import dataclass
import math
import re
from .operations_store import json_text

MAX_GAP_SECONDS=15


def finite_number(value):
    return type(value) in (int,float) and (type(value) is int or math.isfinite(value))

@dataclass(frozen=True)
class Observation:
    metric: str
    source_id: str
    entity_id: str
    sample_id: str
    sampled_at: float
    observed_at: float|None
    value: float|None
    unit: str
    epoch: str='demo-alert-epoch-1'
    origin: str='simulated'

    def __post_init__(self):
        for value in (self.source_id,self.entity_id,self.sample_id,self.epoch):
            if type(value) is not str or not re.fullmatch('[A-Za-z0-9_.:-]{1,120}',value):raise ValueError('Invalid observation identity')
        for value in (self.sampled_at,self.observed_at,self.value):
            if value is not None and (not finite_number(value) or not 0<=value<=2**53-1):raise ValueError('Invalid observation scalar')
        if self.origin not in ('simulated','actual') or self.sampled_at is None:raise ValueError('Invalid observation provenance/time')


def emit(db,alert_id,kind,at,details,actor=None):
    db.execute('INSERT INTO alert_events(alert_id,kind,observed_at,actor,details_json) VALUES (?,?,?,?,?)',
               (alert_id,kind,at,actor,json_text(details)))


def target_level(rule,value,current):
    if rule['kind']=='boolean':return 'critical' if value==1 else 'resolve' if current else None
    if current=='critical' and value>=rule['critical']-rule['hysteresis']:return 'critical'
    if value>=rule['critical']:return 'critical'
    if current and value>=rule['warning']-rule['hysteresis']:return 'warning'
    if value>=rule['warning']:return 'warning'
    return 'resolve' if current else None


def evaluate(db,observation,mode='demo'):
    o=observation
    if o.origin!=('simulated' if mode=='demo' else 'actual'):raise ValueError('Observation origin differs from database mode')
    rule=db.execute('SELECT * FROM alert_rules WHERE metric=?',(o.metric,)).fetchone()
    if rule is None:raise ValueError('Unknown alert metric')
    if o.unit!=rule['unit'] or rule['kind']=='boolean' and o.value not in (0,1,None):raise ValueError('Observation unit/type mismatch')
    key=json_text([rule['id'],o.source_id,o.entity_id,o.origin])
    existing=db.execute('SELECT * FROM alert_states WHERE dedup_key=?',(key,)).fetchone()
    if existing is not None and existing['last_sample_at'] is not None and o.sampled_at<=existing['last_sample_at']:
        return 'ignored_duplicate_or_old'
    db.execute('INSERT OR IGNORE INTO alert_states(dedup_key,rule_id,source_id,entity_id,origin) VALUES (?,?,?,?,?)',
               (key,rule['id'],o.source_id,o.entity_id,o.origin))
    state=dict(db.execute('SELECT * FROM alert_states WHERE dedup_key=?',(key,)).fetchone())
    active=db.execute('SELECT * FROM alerts WHERE id=? AND status=\'active\'',(state['active_alert_id'],)).fetchone()
    quality='missing' if o.value is None or o.observed_at is None else 'stale' if not 0<=o.sampled_at-o.observed_at<=15 else 'valid'
    if state['last_epoch']!=o.epoch or state['last_sample_at'] is not None and o.sampled_at-state['last_sample_at']>MAX_GAP_SECONDS:
        state.update(pending_target=None,pending_since=None)
    if not rule['enabled'] or quality!='valid':state.update(pending_target=None,pending_since=None)
    else:
        current=active['severity'] if active else None
        target=target_level(rule,o.value,current)
        if active:
            db.execute('UPDATE alerts SET last_seen_at=?,last_value=?,sample_count=sample_count+1 WHERE id=?',
                       (o.observed_at,o.value,active['id']))
        if target is None or target==current:
            state.update(pending_target=None,pending_since=None)
        else:
            if state['pending_target']!=target:state.update(pending_target=target,pending_since=o.sampled_at)
            duration=rule['resolve_seconds'] if target=='resolve' else rule['duration_seconds']
            if o.sampled_at-state['pending_since']>=duration:
                if target=='resolve':
                    db.execute("UPDATE alerts SET status='resolved',resolved_at=?,resolution_reason='condition_cleared' WHERE id=?",(o.sampled_at,active['id']))
                    emit(db,active['id'],'resolved',o.sampled_at,{'reason':'condition_cleared','value':o.value})
                    state['active_alert_id']=None
                elif active is None:
                    cursor=db.execute('''INSERT INTO alerts(dedup_key,rule_id,rule_revision,source_id,entity_id,origin,severity,status,
                        started_at,opened_at,last_seen_at,last_value) VALUES (?,?,?,?,?,?,?,'active',?,?,?,?)''',
                        (key,rule['id'],rule['revision'],o.source_id,o.entity_id,o.origin,target,state['pending_since'],o.sampled_at,o.observed_at,o.value))
                    state['active_alert_id']=cursor.lastrowid
                    emit(db,cursor.lastrowid,'opened',o.sampled_at,{'severity':target,'value':o.value,'duration_seconds':duration})
                else:
                    escalation=target=='critical'
                    db.execute('UPDATE alerts SET severity=?,acknowledged_at=?,acknowledged_by=? WHERE id=?',
                               (target,None if escalation else active['acknowledged_at'],None if escalation else active['acknowledged_by'],active['id']))
                    emit(db,active['id'],'escalated' if escalation else 'downgraded',o.sampled_at,{'severity':target,'value':o.value})
                state.update(pending_target=None,pending_since=None)
    db.execute('''UPDATE alert_states SET active_alert_id=?,pending_target=?,pending_since=?,last_sample_at=?,last_sample_id=?,
        last_epoch=?,data_status=?,latest_value=? WHERE dedup_key=?''',
        (state['active_alert_id'],state['pending_target'],state['pending_since'],o.sampled_at,o.sample_id,o.epoch,quality,o.value,key))
    return quality


def rule_values(rule,body):
    required={'revision','warning','critical','hysteresis','duration_seconds','resolve_seconds','enabled'}
    if type(body) is not dict or set(body)!=required:raise ValueError('Send the complete rule configuration and revision')
    for key in ('revision','duration_seconds','resolve_seconds'):
        if type(body[key]) is not int or not (1<=body[key]<=2147483647 if key=='revision' else 0<=body[key]<=3600):raise ValueError('Invalid integer rule duration/revision')
    for key in ('warning','critical','hysteresis'):
        if not finite_number(body[key]):raise ValueError('Thresholds must be finite numbers')
    if type(body['enabled']) is not bool:raise ValueError('Enabled must be boolean')
    w,c,h=(body[key] for key in ('warning','critical','hysteresis'))
    if rule['kind']=='boolean':
        if (w,c,h)!=(1,1,0):raise ValueError('Failure rules require fixed boolean thresholds1/1 and hysteresis0')
    elif not 0<w<c<=(120 if rule['unit']=='Celsius' else 100) or not 0<=h<min(w,c-w):
        raise ValueError('Require0<warning<critical, and nonnegative hysteresis below threshold spacing')
    return body


def update_rule(db,rule_id,body,actor,at):
    rule=db.execute('SELECT * FROM alert_rules WHERE id=?',(rule_id,)).fetchone()
    if rule is None:return 'not_found'
    values=rule_values(rule,body)
    if values['revision']!=rule['revision']:return 'conflict'
    changed=any(values[key]!=(bool(rule[key]) if key=='enabled' else rule[key]) for key in values if key!='revision')
    if not changed:return 'unchanged'
    for active in db.execute("SELECT id FROM alerts WHERE rule_id=? AND status='active'",(rule_id,)).fetchall():
        db.execute("UPDATE alerts SET status='resolved',resolved_at=?,resolution_reason='configuration_changed' WHERE id=?",(at,active['id']))
        emit(db,active['id'],'configuration_superseded',at,{'reason':'configuration_changed','not_health_recovery':True},actor)
    db.execute('UPDATE alert_states SET active_alert_id=NULL,pending_target=NULL,pending_since=NULL WHERE rule_id=?',(rule_id,))
    db.execute('''UPDATE alert_rules SET warning=?,critical=?,hysteresis=?,duration_seconds=?,resolve_seconds=?,enabled=?,
                  revision=revision+1,updated_at=? WHERE id=?''',
               (values['warning'],values['critical'],values['hysteresis'],values['duration_seconds'],values['resolve_seconds'],int(values['enabled']),at,rule_id))
    return 'updated'


def acknowledge(db,alert_id,actor,at):
    row=db.execute('SELECT * FROM alerts WHERE id=?',(alert_id,)).fetchone()
    if row is None:return 'not_found'
    if row['status']!='active':return 'resolved'
    if row['acknowledged_at'] is not None:return 'unchanged'
    db.execute('UPDATE alerts SET acknowledged_at=?,acknowledged_by=? WHERE id=?',(at,actor,alert_id))
    emit(db,alert_id,'acknowledged',at,{'severity':row['severity']},actor)
    return 'acknowledged'

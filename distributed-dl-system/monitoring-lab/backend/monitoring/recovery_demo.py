"""Local simulator only: no HTTP, SSH, MQTT, relay or real recovery implementation."""
import json
import time
from .operations_store import json_text

NODES=('pi01','pi02','pi03')
ACTIONS=('simulate_power_on','simulate_power_off','simulate_recovery')


def clock(db):
    row=db.execute('SELECT simulated_at,steps FROM demo_clock WHERE id=1').fetchone()
    return dict(row) if row else {'simulated_at':None,'steps':0}


def ensure_clock(db):
    db.execute('INSERT OR IGNORE INTO demo_clock VALUES (1,?,0)',(int(time.time()//10)*10,))
    return clock(db)['simulated_at']


def event(db,node,kind,at,message,details=None,action_id=None,job_id=None):
    db.execute('INSERT INTO recovery_events(action_id,node_id,job_id,kind,simulated_at,message,details_json) VALUES (?,?,?,?,?,?,?)',
               (action_id,node,job_id,kind,at,message,json_text(details or {})))


def node_connectivity(db,node,online,at):
    old=db.execute('SELECT connectivity FROM demo_nodes WHERE node_id=?',(node,)).fetchone()
    connection='online' if online else 'offline';health='healthy' if online else 'unreachable'
    db.execute('UPDATE demo_nodes SET connectivity=?,agent_health=?,observed_at=? WHERE node_id=?',(connection,health,at,node))
    if old and old['connectivity']!=connection:
        event(db,node,'worker_reconnected' if online else 'worker_offline',at,
              'SIMULATED agent connectivity changed; electrical power remains unmeasured.',{'connectivity':connection})


def snapshot(db):
    nodes=[]
    for row in db.execute('SELECT * FROM demo_nodes ORDER BY node_id'):
        nodes.append({**dict(row),'origin':'simulated','source_id':'demo-recovery-v1',
            'electrical_power_state':'unknown','electrical_measurement_available':False,
            'esp32_observation_origin':'simulated' if row['esp32_status'] is not None else 'unknown',
            'actual_esp32_connection_available':False,
            'note':'Connectivity, agent health, ESP32 connection and simulated power are separate signals. No electrical sensor was read.'})
    events=[{**dict(row),'details':json.loads(row['details_json']),'origin':'simulated','source_id':'demo-recovery-v1'}
            for row in db.execute('SELECT * FROM recovery_events ORDER BY id DESC LIMIT 100')]
    for row in events:row.pop('details_json')
    attempts=[{**dict(row),'origin':'simulated','source_id':'demo-recovery-v1'} for row in db.execute('SELECT * FROM recovery_attempts ORDER BY id DESC LIMIT 50')]
    return {'schema_version':1,'origin':'simulated','source_id':'demo-recovery-v1','clock':clock(db),'nodes':nodes,'events':events,'attempts':attempts,
            'migrations':[{'job_id':row['job_id'],'from_worker':row['from_worker'],'to_worker':row['to_worker'],'checkpoint_step':row['checkpoint_step'],
                           'simulated_at':row['simulated_at'],'origin':'simulated','action_id':row['action_id']} for row in attempts if row['from_worker']!=row['to_worker']],
            'controls':{'demo_only':True,'simulated_actions_enabled':True,'live_power_controls':False,'external_command_transport':False,'actions':list(ACTIONS)},
            'limits':{'events':100,'attempts':50},
            'counts':{'events':db.execute('SELECT COUNT(*) FROM recovery_events').fetchone()[0],'attempts':db.execute('SELECT COUNT(*) FROM recovery_attempts').fetchone()[0]},
            'note':'Local recovery lab; actions do not modify job analytics, worker agents or other independent page replays.'}


def action(db,node,name,request_id,actor):
    if node not in NODES or name not in ACTIONS:raise ValueError('Unknown simulated node/action')
    old=db.execute('SELECT * FROM demo_actions WHERE request_id=?',(request_id,)).fetchone()
    if old:
        if old['node_id']!=node or old['action']!=name:return None
        return json.loads(old['result_json'])
    at=ensure_clock(db)
    event(db,node,'simulated_action_requested',at,'SIMULATED action accepted locally. No command sent.',{'action':name},request_id)
    if name in ('simulate_power_on','simulate_power_off'):
        state='on' if name=='simulate_power_on' else 'off'
        db.execute('UPDATE demo_nodes SET simulated_power_state=? WHERE node_id=?',(state,node))
        event(db,node,'simulated_power_state',at,'SIMULATED power card updated only; heartbeat and actual electrical state unchanged.',{'simulated_power_state':state},request_id)
    else:
        target='pi02' if node=='pi01' else 'pi01';job='demo-recovery-job'
        for kind,message in (('checkpoint_selected','SIMULATED committed checkpoint metadata step80 selected.'),
                             ('checkpoint_copied','SIMULATED copy completed; this does not confirm training-state restoration.'),
                             ('training_state_restored','SIMULATED trainer acknowledged model/optimizer restoration.'),
                             ('job_migrated','SIMULATED job migration recorded in monitoring only.')):
            event(db,node,kind,at,message,{'checkpoint_step':80,'from_worker':node,'to_worker':target},request_id,job)
        db.execute('INSERT INTO recovery_attempts(action_id,node_id,job_id,from_worker,to_worker,checkpoint_step,status,simulated_at) VALUES (?,?,?,?,?,80,\'simulated_success\',?)',
                   (request_id,node,job,node,target,at))
        node_connectivity(db,node,True,at)
    result={'request_id':request_id,'node_id':node,'action':name,'status':'simulated_success','origin':'simulated',
            'simulated_at':at,'external_command_sent':False,'electrical_power_state':'unknown'}
    db.execute('INSERT INTO demo_actions VALUES (?,?,?,?,?,?,?)',(request_id,node,name,actor,at,time.time(),json_text(result)))
    return result

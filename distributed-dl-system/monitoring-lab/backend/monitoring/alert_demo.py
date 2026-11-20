"""Bounded simulation-clock observations; never reads real collectors or hardware."""
from .alert_engine import Observation,evaluate
from .recovery_demo import NODES,ensure_clock,node_connectivity,event

SCENARIOS={'baseline':'Baseline resources · retain node connectivity','healthy':'Healthy simulated nodes',
 'warning':'Resource warning thresholds','critical':'Resource critical thresholds','worker_offline':'Worker offline',
 'nfs_unavailable':'NFS mount unavailable','collector_failure':'Collector failure','cache_warning':'Application cache occupancy',
 'missing':'Missing observations','stale':'Stale observations'}


def observations(db,scenario,at,step):
    result=[];nodes={row['node_id']:row for row in db.execute('SELECT * FROM demo_nodes')}
    for node in NODES:
        offline=nodes[node]['connectivity']=='offline'
        values={'node.cpu.utilization':35,'node.memory.utilization':50,'node.temperature':48,
                'node.disk.utilization':45,'cache.occupancy':25.3,'node.offline':int(offline)}
        if scenario=='warning':values.update({'node.cpu.utilization':85,'node.memory.utilization':86,'node.temperature':78,'node.disk.utilization':89,'cache.occupancy':85})
        if scenario=='critical':values.update({'node.cpu.utilization':98,'node.memory.utilization':98,'node.temperature':90,'node.disk.utilization':98,'cache.occupancy':98})
        if scenario=='cache_warning':values['cache.occupancy']=87
        for metric,value in values.items():
            if metric!='node.offline' and offline:value=None
            if scenario=='missing':value=None
            observed=at-60 if scenario=='stale' else at
            unit='boolean' if metric=='node.offline' else 'Celsius' if metric=='node.temperature' else 'percent'
            source='demo-alert-cache-v1' if metric=='cache.occupancy' else 'demo-alert-node-v1'
            result.append(Observation(metric,source,node,f'step-{step}-{metric}',at,observed,value,unit))
    for metric,source,entity,value in (
        ('nfs.mount.unavailable','demo-alert-nfs-v1','pi03-inputs',int(scenario=='nfs_unavailable')),
        ('collector.failure','demo-alert-collector-v1','collector-demo',int(scenario=='collector_failure'))):
        result.append(Observation(metric,source,entity,f'step-{step}-{metric}',at,at-60 if scenario=='stale' else at,None if scenario=='missing' else value,'boolean'))
    return result


def run(db,scenario,steps):
    at=ensure_clock(db)
    if scenario=='healthy':
        for node in NODES:node_connectivity(db,node,True,at)
    elif scenario=='worker_offline':node_connectivity(db,'pi03',False,at)
    latest=[]
    for _ in range(steps):
        row=db.execute('SELECT * FROM demo_clock WHERE id=1').fetchone();at=row['simulated_at']+10;step=row['steps']+1
        latest=observations(db,scenario,at,step)
        for observation in latest:evaluate(db,observation)
        for alert in db.execute("SELECT id,entity_id FROM alerts WHERE rule_id='worker_offline' AND opened_at=?",(at,)).fetchall():
            event(db,alert['entity_id'],'worker_offline_detected',at,'SIMULATED offline alert duration requirement met; electrical state remains unknown.',{'alert_id':alert['id']})
        db.execute('UPDATE demo_clock SET simulated_at=?,steps=? WHERE id=1',(at,step))
    return {'origin':'simulated','scenario':scenario,'steps_evaluated':steps,'simulated_at':at,
            'clock_note':'Explicit simulation time, not elapsed wall time. No live metric was sampled.',
            'observations':[{'metric':o.metric,'source_id':o.source_id,'entity_id':o.entity_id,'value':o.value,'unit':o.unit,
                             'sampled_at':o.sampled_at,'observed_at':o.observed_at,'origin':o.origin} for o in latest]}

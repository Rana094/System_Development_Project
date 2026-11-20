"""Read-only report projections. Demo sources never establish real performance."""
from . import demo, nfs_views, cache_views, job_views
from .experiments import compare, now

KINDS = {'cluster': 'Cluster performance', 'nfs': 'NFS performance', 'cache': 'Cache efficiency',
         'jobs': 'Job execution', 'recovery': 'Fault recovery', 'experiments': 'Experiment comparison', 'alerts': 'Alerts'}


def generate(kind, who, db, at, records, baseline):
    rows = []
    def add(entity, metric, value, unit, source, *, origin='simulated', status=None, sample_at=None, note=''):
        rows.append(dict(entity=entity, metric=metric, value=value, unit=unit, source_id=source, origin=origin,
                         status=status or ('unavailable' if value is None else 'available'),
                         sample_at=sample_at or demo.stamp(at), note=note))
    if kind=='cluster':
        data=demo.overview(who,at)
        for key,value in data['summary'].items():
            if isinstance(value,int):add('cluster',key,value,'count','demo-v1')
        for name,item in data['summary']['metrics'].items():
            add('cluster',name,item['value'],item['unit'],'demo-v1',status=item['status'],note='Partial coverage: fresh pi01 only,1 of3 configured workers. NIC traffic is not NFS throughput.')
    elif kind=='nfs':
        data=nfs_views.snapshot('healthy',at,5,{})
        for mount in data['mounts']:
            for name,item in mount['metrics'].items():
                add(mount['mount_id'],name,item['value'],item['unit'],'demo-nfs-v1',status=item['status'],note=f"Per client mount,5s delta window. {mount['worker_id']} {mount['access']}; server metrics not measured.")
    elif kind=='cache':
        data=cache_views.snapshot('distribution',at)
        for worker in data['application']['workers']:
            for name,unit in (('used_bytes','bytes'),('capacity_bytes','bytes'),('utilization_percent','percent'),('lookup_hits','count'),('lookup_misses','count'),('hit_ratio_percent','percent')):
                # Worker usage schema calls its unique logical byte total logical_verified_bytes.
                key='logical_verified_bytes' if name=='used_bytes' else name
                add(worker['worker_id'],name,worker.get(key),unit,'demo-cache-v1',note='Application cache only. Logical verified bytes, not physical blocks; do not add FS-Cache or NFS.')
        for dataset in data['application']['datasets']:
            for worker in dataset['workers']:
                add(dataset['id']+':'+worker['worker_id'],'coverage_percent',worker.get('coverage_percent'),'percent','demo-cache-v1',note='Verified immutable file/chunk evidence only; unknown coverage remains unavailable.')
        for worker in data['fscache']['workers']:
            for name,unit in (('read_operations_total','operations'),('write_operations_total','operations'),('objects_culled_total','count'),('backing_used_bytes','bytes'),('hit_ratio_percent','percent')):
                add(worker['worker_id'],name,worker[name],unit,'demo-fscache-v1',note='Linux FS-Cache only, cumulative counters within synthetic epoch; operations are not hits/misses. '+worker['reason'])
    elif kind in ('jobs','recovery'):
        for job in job_views.visible_jobs(who,'standard',at):
            if kind=='jobs':
                data=job_views.detail(job,at)
                add(job.id,'status',job.status,'state','demo-jobs-v1')
                add(job.id,'world_size',job.world_size,'workers','demo-jobs-v1')
                add(job.id,'progress_percent',data['progress_percent'],'percent','demo-jobs-v1')
                latest=job.attempts[-1] if job.attempts else None
                if latest:
                    for series in job_views.history(job,latest.number,None,at)['series']:
                        if series['items']:
                            item=series['items'][-1]
                            add(job.id,series['name'],item['value'],item['unit'],'demo-jobs-v1',sample_at=item['sample_at'],note=f'Attempt{latest.number}; coordinator loss/accuracy/progress. Group throughput requires all ranks; no synchronization metric.')
            else:
                data=job_views.recovery(job)
                for name in ('fault_to_detection_seconds','detection_to_restore_seconds','resume_latency_seconds'):
                    add(job.id,name,data[name],'seconds','demo-jobs-v1',note='Recorded synthetic trainer events; physical fault timestamp unknown. Copy is not restore.')
        if kind=='recovery':
            count=db.execute('SELECT COUNT(*) FROM recovery_attempts').fetchone()[0]
            add('local simulator','recorded_attempts',count,'count','demo-recovery-v1',note='Monitoring-local simulator only; zero means no local recorded actions, not zero physical failures. Phase6 UI incomplete.')
    elif kind=='alerts':
        counts=db.execute('SELECT status,severity,COUNT(*) n FROM alerts GROUP BY status,severity ORDER BY status,severity').fetchall()
        for row in counts:add('monitoring alerts',row['status']+'.'+row['severity'],row['n'],'count','demo-alert-engine-v1',note='Persisted explicit simulation evaluations only; not current cluster health.')
        for row in db.execute('SELECT a.id,a.entity_id,a.rule_id,a.severity,a.status,a.last_value,a.last_seen_at,a.source_id,a.origin,r.unit FROM alerts a JOIN alert_rules r ON r.id=a.rule_id ORDER BY a.id DESC LIMIT 200'):
            add(row['entity_id'],row['rule_id'],row['last_value'],row['unit'],row['source_id'],origin=row['origin'],status=row['status'],sample_at=demo.stamp(row['last_seen_at']),note=f"Alert{row['id']} {row['severity']}; latest200 instances, counts cover all. Simulation clock is independent of resource replay.")
    elif kind=='experiments':
        comparison=compare(records,baseline)
        for group in comparison['groups']:
            origins={row['origin'] for row in records if row['scheduling_strategy']==group['strategy']}
            origin=next(iter(origins)) if len(origins)==1 else 'mixed_uncomparable'
            for name,value in group['metrics'].items():
                note=f"n={value['n']}/{value['total_runs']}; sample SD={value['sample_sd']}; cache={', '.join(group['cache_conditions'])}."
                add(group['strategy'],name+'.mean',value['mean'],value['unit'],'monitoring-experiments-v1',origin=origin,note=note)
                add(group['strategy'],name+'.improvement',value['improvement_percent'],'percent','monitoring-experiments-v1',origin=origin,note=value['improvement_unavailable_reason'] or f'Compared with{baseline}; ratio of means, not significance.')
    return dict(report_kind=kind,title=KINDS[kind],watermark='SIMULATED · DEMO REPORT',mode='demo',
                generated_for=who['id'],generated_at=now(),snapshot_at=demo.stamp(at),origin='simulated',rows=rows,
                note='No real experimental result is generated. User-reported inputs remain unverified and retain their own origin. Independent demo sources describe different replay scenarios; never join them as one incident. Report is a point-in-time projection, not a retained telemetry window. Exports regenerate current records; snapshot_at anchors replay metrics only.',
                comparison=compare(records,baseline) if kind=='experiments' else None)

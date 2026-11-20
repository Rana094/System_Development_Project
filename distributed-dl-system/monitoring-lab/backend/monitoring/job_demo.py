"""Deterministic window-relative training and recorded-decision fixtures. No I/O."""
from dataclasses import replace
from .job_schema import (JobAttempt,JobCheckpoint,JobRecord,JobSourceUnavailable,RankSeries,RecoveryEvent,
    SchedulerCandidate,SchedulerDecision,SchedulerSourceUnavailable,TrainingLog,TrainingPoint)

SCENARIOS={'standard':'Single-worker and DDP training','missing_training_metrics':'Missing training instrumentation',
           'missing_scheduler_information':'Missing scheduler information','job_source_unavailable':'Job source unavailable',
           'scheduler_source_unavailable':'Scheduler source unavailable'}
MB=1_000_000;GIB=1024**3


def attempt(number,workers,start,end,status,first_step,last_step,missing=False):
    ranks=[]
    for rank,worker in enumerate(workers):
        instrumented=not missing and not(len(workers)==3 and rank==2)
        points=[]
        for index in range(17):
            step=first_step+(last_step-first_step)*index//16
            time=start+(end-start)*index/16
            gap=status=='FAILED' and index==5
            points.append(TrainingPoint(time,step if instrumented and not gap else None,
                (step-first_step)*128 if instrumented and not gap else None,
                round(1.2/(1+step/90)+rank*.025,4) if instrumented and not gap else None,
                round(48+43*step/(step+100)-rank*.5,3) if instrumented and not gap else None))
        ranks.append(RankSeries(rank,worker,instrumented,tuple(points)))
    return JobAttempt(number,len(workers),status,start,end if status!='RUNNING' else None,tuple(ranks))


class DemoJobMonitoringAdapter:
    def __init__(self,scenario='standard'):
        if scenario not in SCENARIOS:raise ValueError('Unknown analytics scenario')
        self.scenario=scenario

    def snapshot(self,at):
        if self.scenario=='job_source_unavailable':raise JobSourceUnavailable('Demo job source unavailable')
        missing=self.scenario=='missing_training_metrics'
        a1=attempt(1,('pi01',),at-2400,at-1500,'FAILED',0,100,missing)
        a2=attempt(2,('pi01',),at-1380,at,'RUNNING',80,240,missing)
        cp1=JobCheckpoint('demo-101-a1-cp80',1,80,'committed',1,(0,),2*MB,at-1650)
        cp2=JobCheckpoint('demo-101-a2-cp160',2,160,'committed',1,(0,),2*MB,at-690)
        candidate=JobCheckpoint('demo-101-a2-cp240',2,240,'candidate',1,(),None,at)
        events=tuple(RecoveryEvent('demo-recovery-'+str(index),number,kind,at+offset,message,checkpoint) for index,(number,kind,offset,message,checkpoint) in enumerate((
            (1,'attempt_failed',-1500,'[DEMO] First attempt stopped; physical fault timestamp not recorded.',None),
            (1,'failure_detected',-1480,'[DEMO] Controller recorded attempt failure.',None),
            (2,'replacement_selected',-1450,'[DEMO] Replacement attempt allocated on pi01.',None),
            (2,'checkpoint_selected',-1440,'[DEMO] Committed step80 checkpoint selected.',cp1.id),
            (2,'checkpoint_copied',-1430,'[DEMO] Copy acknowledged; training restoration not yet confirmed.',cp1.id),
            (2,'training_state_restored',-1400,'[DEMO] Trainer acknowledged model/optimizer restoration at step80.',cp1.id),
            (2,'training_resumed',-1380,'[DEMO] Training resumed; this is an explicit trainer event.',cp1.id))))
        definitions=(('demo-job-101','Image classifier','demo-student','RUNNING','TRAINING',1,(a1,a2),(cp1,cp2,candidate),events),
          ('demo-job-102','Distributed experiment','demo-peer','RUNNING','TRAINING',3,
           (attempt(1,('pi02','pi01','pi03'),at-900,at,'RUNNING',0,160,missing),),
           (JobCheckpoint('demo-102-a1-cp80',1,80,'committed',3,(0,1,2),6*MB,at-450),
            JobCheckpoint('demo-102-a1-cp160',1,160,'candidate',3,(0,1),4*MB,at)),()),
          ('demo-job-103','Checkpoint example','demo-student','QUEUED','WAITING_FOR_RESOURCES',1,(),(),()),
          ('demo-job-104','Model comparison','demo-peer','QUEUED','WAITING_FOR_RESOURCES',3,(),(),()),
          ('demo-job-105','Completed validation run','demo-student','COMPLETED','COMPLETED',1,
           (attempt(1,('pi02',),at-5400,at-3600,'COMPLETED',0,600,missing),),
           (JobCheckpoint('demo-105-final',1,600,'committed',1,(0,),2*MB,at-3600),),()),
          ('demo-job-106','Interrupted experiment','demo-peer','FAILED','FAILED',1,
           (attempt(1,('pi03',),at-2100,at-900,'FAILED',0,90,missing),),(),()))
        jobs=[]
        for id,name,owner,status,phase,world,attempts,checkpoints,recovery in definitions:
            logs=[]
            for record in attempts:
                for rank in record.ranks:
                    for index,point in enumerate(rank.points[::4]):
                        logs.append(TrainingLog(f'{id}-a{record.number}-r{rank.rank}-{index}',record.number,rank.rank,rank.worker_id,
                            point.observed_at,'ERROR' if record.status=='FAILED' and index==4 else 'INFO',
                            f'[DEMO] {name}; rank{rank.rank}; '+(f'global_step={point.global_step}' if point.global_step is not None else 'structured training metrics unavailable')))
            jobs.append(JobRecord(id,name,owner,status,phase,world,600,10,at-600 if not attempts else attempts[0].started_at-120,
                                  attempts,checkpoints,recovery,tuple(sorted(logs,key=lambda item:item.observed_at))))
        return tuple(jobs)


class DemoSchedulerDecisionAdapter:
    def __init__(self,scenario='standard'):
        if scenario not in SCENARIOS:raise ValueError('Unknown analytics scenario')
        self.scenario=scenario

    def snapshot(self,at):
        if self.scenario=='scheduler_source_unavailable':raise SchedulerSourceUnavailable('Demo scheduler source unavailable')
        def candidate(worker,eligible,cores,ram,cpu,cached,reason):
            return SchedulerCandidate(worker,eligible,cores,ram,cpu,cached,502*MB,
                'verified_snapshot' if cached is not None else 'unavailable',(reason,))
        candidates=(candidate('pi01',True,3,4*GIB,25,502*MB,'[DEMO TRACE] Resource constraints met; complete application-cache replica.'),
                    candidate('pi02',True,2,3*GIB,40,500*MB,'[DEMO TRACE] Resource constraints met;2MB logical payload remains remote.'),
                    candidate('pi03',False,0,GIB//2,85,None,'[DEMO TRACE] Available cores below the recorded requirement.'))
        ddp=tuple(candidate(worker,True,2,3*GIB,22+rank*7,cached,'[DEMO TRACE] Recorded compatibility/resource checks passed.') for rank,(worker,cached) in enumerate((('pi02',500*MB),('pi01',502*MB),('pi03',0))))
        decisions=(SchedulerDecision('decision-101','demo-job-101',2,at-1450,1,1,GIB,'cache_locality_demo',candidates,('pi01',),
                                    ('[DEMO TRACE] Selected pi01 from eligible workers using recorded application-cache locality.',)),
                   SchedulerDecision('decision-102','demo-job-102',1,at-900,3,1,GIB//2,'resource_group_demo',ddp,('pi02','pi01','pi03'),
                                    ('[DEMO TRACE] Selected all3 eligible workers for the requested DDP group.',)),
                   SchedulerDecision('decision-104','demo-job-104',None,at-120,3,None,None,None,None,None,None),
                   SchedulerDecision('decision-103','demo-job-103',None,at-90,1,1,16*GIB,'resource_demo',
                     tuple(candidate(worker,False,2,4*GIB,30,None,'[DEMO TRACE]16GiB requested memory exceeds recorded available memory.') for worker in ('pi01','pi02','pi03')),(),
                     ('[DEMO TRACE] No worker met the recorded memory constraint; selection deferred.',)))
        if self.scenario=='missing_scheduler_information':
            decisions=tuple(replace(item,candidates=None,selected_workers=None,recorded_reasons=None,
                                    requested_cores_per_worker=None,requested_memory_bytes_per_worker=None,policy=None) for item in decisions)
        return tuple(sorted(decisions,key=lambda item:item.observed_at,reverse=True))

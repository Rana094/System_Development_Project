"""Owner-safe job projections and reset-aware processed-sample throughput."""
from dataclasses import asdict
from datetime import datetime,timezone
from .job_demo import DemoJobMonitoringAdapter,DemoSchedulerDecisionAdapter
from .job_schema import METRICS,JobRecord
from .responses import ApiError


def stamp(at):return datetime.fromtimestamp(at,timezone.utc).isoformat(timespec='microseconds').replace('+00:00','Z')


def throughput(previous,current,max_gap=300):
    if previous is None:return None,['no_baseline']
    elapsed=current.observed_at-previous.observed_at
    if elapsed<=0:return None,['non_increasing_timestamp']
    if elapsed>max_gap:return None,['sampling_gap']
    if current.processed_samples is None or previous.processed_samples is None:return None,['instrumentation_missing']
    if current.processed_samples<previous.processed_samples:return None,['counter_reset']
    return (current.processed_samples-previous.processed_samples)/elapsed,[]


def visible_jobs(who,scenario,at):
    records=DemoJobMonitoringAdapter(scenario).snapshot(at)
    if type(records) is not tuple or len(records)>50 or any(not isinstance(item,JobRecord) for item in records) or len({item.id for item in records})!=len(records):raise ValueError('Invalid job snapshot')
    return [job for job in records if who['role']=='admin' or job.owner==who['owner']]


def visible_job(who,scenario,at,job_id):
    record=next((job for job in visible_jobs(who,scenario,at) if job.id==job_id),None)
    if record is None:raise ApiError(404,'NOT_FOUND','Job not found.')
    return record


def metric(job,attempt,name,value,at,anchor,*,rank=None,flags=(),window=None):
    return {'name':name,'kind':'gauge','unit':METRICS[name],'value':value,'origin':'simulated',
            'calculation':'derived' if name in ('job.training.samples_rate','job.training.epoch') else 'observed',
            'scope':'job' if rank is None else 'rank','entity_id':job.id if rank is None else f'{job.id}:a{attempt.number}:r{rank}',
            'dimensions':{'job_id':job.id,'attempt':attempt.number,'rank':rank,'world_size':attempt.world_size,
                          'aggregation':'sum_rank_processed_samples' if rank is None and name=='job.training.samples_rate' else 'coordinator_rank_0' if rank is None and attempt.world_size>1 else 'rank_observation'},
            'source':{'id':'demo-jobs-v1','adapter':'demo_jobs','schema_version':'1','source_mode':'demo'},
            'status':'unavailable' if value is None else 'stale' if anchor-at>15 else 'fresh',
            'observed_at':None if value is None else stamp(at),'sample_at':stamp(at),'collected_at':stamp(anchor),
            'age_seconds':None if value is None else anchor-at,'stale_after_seconds':15,
            'window_seconds':window,'reset_id':f'{job.id}:attempt:{attempt.number}',
            'input_sample_ids':[f'{job.id}:a{attempt.number}:{name}:r{rank if rank is not None else "group"}:{stamp(at)}'],
            'quality_flags':list(flags) if flags else ['instrumentation_missing'] if value is None else []}


def history(job,attempt_number,rank,anchor):
    attempt=next((item for item in job.attempts if item.number==attempt_number),None)
    if attempt is None:raise ApiError(400,'BAD_REQUEST','Attempt not recorded for this job.')
    if rank is not None and rank not in range(attempt.world_size):raise ApiError(400,'BAD_REQUEST','Rank not in this attempt.')
    members={item.rank:item for item in attempt.ranks};reference=members[0 if rank is None else rank]
    series={name:[] for name in METRICS};steps_per_epoch=job.target_steps//job.target_epochs
    for index,point in enumerate(reference.points):
        previous=reference.points[index-1] if index else None
        rate,flags=throughput(previous,point)
        covered=int(rate is not None)
        if rank is None:
            rates=[];flags=[]
            for member in attempt.ranks:
                if index>=len(member.points) or member.points[index].observed_at!=point.observed_at or index and (index-1>=len(member.points) or member.points[index-1].observed_at!=previous.observed_at):
                    flags.append('unaligned_rank_samples');continue
                value,reason=throughput(member.points[index-1] if index else None,member.points[index])
                flags+=reason
                if value is not None:rates.append(value)
            covered=len(rates);rate=sum(rates) if covered==attempt.world_size else None
            if covered!=attempt.world_size:flags.append('incomplete_rank_coverage')
        values={'job.training.step':point.global_step,
                'job.training.epoch':point.global_step//steps_per_epoch if point.global_step is not None else None,
                'job.loss':point.loss,'job.accuracy':point.accuracy_percent,'job.training.samples_rate':rate}
        for name,value in values.items():
            item=metric(job,attempt,name,value,point.observed_at,anchor,rank=rank,
                        flags=sorted(set(flags)) if name=='job.training.samples_rate' else (),
                        window=point.observed_at-previous.observed_at if previous is not None and name=='job.training.samples_rate' else None)
            if name=='job.training.samples_rate':item['dimensions'].update(covered_ranks=covered,expected_ranks=attempt.world_size if rank is None else 1)
            series[name].append(item)
    return {'schema_version':1,'origin':'simulated','source_id':'demo-jobs-v1','snapshot_at':stamp(anchor),
            'job_id':job.id,'attempt':attempt.number,'rank':rank,'world_size':attempt.world_size,
            'scope_note':'Coordinator progress/loss/accuracy; throughput sums all aligned instrumented ranks.' if rank is None and attempt.world_size>1 else 'Selected rank observations; processed samples may include repeats.',
            'series':[{'name':name,'scope':'job' if rank is None else 'rank','entity_id':job.id if rank is None else f'{job.id}:a{attempt.number}:r{rank}',
                       'origin':'simulated','from':stamp(reference.points[0].observed_at) if reference.points else stamp(attempt.started_at),
                       'to':stamp(reference.points[-1].observed_at) if reference.points else stamp(attempt.started_at),
                       'step_seconds':None,'items':items} for name,items in series.items()]}


def summary(job,at):
    latest=job.attempts[-1] if job.attempts else None
    coordinator=next((item for item in latest.ranks if item.rank==0),None) if latest else None
    point=coordinator.points[-1] if coordinator and coordinator.points else None
    step=point.global_step if point else None
    return {'id':job.id,'name':job.name,'owner':job.owner,'status':job.status,'display_phase':job.display_phase,
            'execution':'ddp' if job.world_size>1 else 'single','world_size':job.world_size,
            'workers':[rank.worker_id for rank in sorted(latest.ranks,key=lambda item:item.rank)] if latest else [],
            'allocation_state':'active' if job.status=='RUNNING' else 'historical' if latest else 'not_allocated',
            'current_attempt':latest.number if latest else None,'target_steps':job.target_steps,'target_epochs':job.target_epochs,
            'global_step':step,'completed_epochs':step//(job.target_steps//job.target_epochs) if step is not None else None,
            'progress_percent':100*step/job.target_steps if step is not None else None,'queued_at':stamp(job.queued_at),
            'origin':'simulated','source_id':'demo-jobs-v1','observed_at':stamp(point.observed_at) if point else None,'snapshot_at':stamp(at)}


def checkpoints(job):
    return [{**asdict(item),'acknowledged_ranks':list(item.acknowledged_ranks),'job_id':job.id,'origin':'simulated',
             'source_id':'demo-jobs-v1','kind':'ddp' if item.world_size>1 else 'single','observed_at':stamp(item.observed_at),
             'recoverable_group':item.state=='committed','note':'Metadata only; no checkpoint payload was opened.'} for item in sorted(job.checkpoints,key=lambda item:item.observed_at)]


def recovery(job):
    events=[{**asdict(item),'job_id':job.id,'origin':'simulated','source_id':'demo-jobs-v1','observed_at':stamp(item.observed_at)} for item in sorted(job.events,key=lambda item:item.observed_at)]
    latest=job.attempts[-1].number if job.attempts else None
    target=[item for item in job.events if item.attempt==latest]
    start=next((item.observed_at for item in job.events if item.kind=='failure_detected' and item.attempt==latest-1),None) if latest else None
    restored=next((item.observed_at for item in target if item.kind=='training_state_restored'),None)
    resumed=next((item.observed_at for item in target if item.kind=='training_resumed'),None)
    confirmed=restored is not None and resumed is not None and restored<=resumed
    return {'items':events,'status':'confirmed_resume' if confirmed else 'not_recorded',
            'fault_to_detection_seconds':None,'fault_to_detection_reason':'Physical fault timestamp not recorded.',
            'detection_to_restore_seconds':restored-start if start is not None and restored is not None and start<=restored else None,
            'resume_latency_seconds':resumed-start if confirmed and start is not None and start<=resumed else None,
            'note':'Checkpoint copying is not model/optimizer restoration; only explicit trainer acknowledgment confirms restoration.'}


def detail(job,at):
    latest=job.attempts[-1] if job.attempts else None
    metrics={row['name']:row['items'][-1] for row in history(job,latest.number,None,at)['series'] if row['items']} if latest else {}
    return {**summary(job,at),'attempts':[{'number':attempt.number,'world_size':attempt.world_size,'status':attempt.status,
                'started_at':stamp(attempt.started_at),'finished_at':stamp(attempt.finished_at) if attempt.finished_at is not None else None,
                'ranks':[{'rank':rank.rank,'worker_id':rank.worker_id,'instrumented':rank.instrumented} for rank in sorted(attempt.ranks,key=lambda item:item.rank)]}
                for attempt in job.attempts],
            'latest_metrics':metrics,'metric_scope_note':'DDP job loss/accuracy/progress are coordinator observations, not global reductions.',
            'synchronization_metrics':[{'name':name,'unit':unit,'value':None,'status':'unavailable','reason':'Synchronization telemetry not instrumented.'}
                for name,unit in (('ddp.all_reduce_duration','seconds'),('ddp.barrier_wait','seconds'),('ddp.gradient_sync_bytes','bytes'),('ddp.rank_skew','seconds'))],
            'checkpoints':checkpoints(job),'recovery':recovery(job)}


def decision_view(item):
    candidates=None if item.candidates is None else [{**asdict(candidate),'recorded_reasons':list(candidate.recorded_reasons) if candidate.recorded_reasons is not None else None,
        'remote_bytes_estimate':candidate.required_bytes-candidate.cached_bytes if candidate.cache_evidence=='verified_snapshot' and candidate.required_bytes is not None and candidate.cached_bytes is not None else None,
        'origin':'simulated','source_id':'demo-scheduler-v1','cache_layer':'application_cache_at_decision'} for candidate in item.candidates]
    selected_rows=[row for row in candidates or [] if row['worker_id'] in (item.selected_workers or ())]
    total=sum(row['remote_bytes_estimate'] for row in selected_rows) if item.selected_workers and len(selected_rows)==len(item.selected_workers) and all(row['remote_bytes_estimate'] is not None for row in selected_rows) else None
    return {**asdict(item),'observed_at':stamp(item.observed_at),'origin':'simulated','source_id':'demo-scheduler-v1','evidence':'synthetic_recorded_trace',
            'candidates':candidates,'selected_workers':list(item.selected_workers) if item.selected_workers is not None else None,
            'recorded_reasons':list(item.recorded_reasons) if item.recorded_reasons is not None else None,
            'trace_status':'partial' if any(value is None for value in (item.candidates,item.selected_workers,item.recorded_reasons,item.policy,item.requested_cores_per_worker,item.requested_memory_bytes_per_worker)) else 'recorded',
            'selected_remote_bytes_estimate':total,'transfer_estimate_basis':'One full application dataset copy per selected worker, including repeated payload across DDP ranks; not measured wire traffic.',
            'note':'Recorded demo information only. No scheduling policy is evaluated or historical reason reconstructed.'}


def decisions(scenario,at):return [decision_view(item) for item in DemoSchedulerDecisionAdapter(scenario).snapshot(at)]

"""Owner-scoped jobs and admin-only recorded scheduler decisions. Demo only."""
from flask import request
from .api import api
from .dashboard_api import checked_args
from .demo import snapshot_at
from .demo_auth import principal
from .job_demo import SCENARIOS
from .job_schema import STATES,WORKERS,JobSourceUnavailable,SchedulerSourceUnavailable
from . import job_views
from .responses import ApiError,success


def options(extra=()):
    checked_args(['scenario','at',*extra])
    scenario=request.args.get('scenario','standard')
    if scenario not in SCENARIOS:raise ApiError(400,'BAD_REQUEST','Unknown job analytics scenario.')
    return scenario,snapshot_at(request.args.get('at'))


def positive(key,default=None,maximum=100):
    raw=request.args.get(key)
    if raw is None:return default
    if len(raw)>3 or not raw.isascii() or not raw.isdigit() or not 1<=int(raw)<=maximum:raise ApiError(400,'BAD_REQUEST','Invalid bounded '+key+'.')
    return int(raw)


def rank_arg():
    raw=request.args.get('rank')
    if raw is None:return None
    if raw not in ('0','1','2'):raise ApiError(400,'BAD_REQUEST','Rank must be0,1 or2.')
    return int(raw)


def get_job(who,scenario,at,job_id):
    try:return job_views.visible_job(who,scenario,at,job_id)
    except JobSourceUnavailable:raise ApiError(503,'JOB_SOURCE_UNAVAILABLE','Job observations are unavailable.') from None


@api.get('/jobs')
def jobs_list():
    who=principal();scenario,at=options(['status','execution','worker_id','limit'])
    status=request.args.get('status');execution=request.args.get('execution');worker=request.args.get('worker_id')
    if status is not None and status not in STATES or execution is not None and execution not in ('single','ddp') or worker is not None and worker not in WORKERS:raise ApiError(400,'BAD_REQUEST','Unknown job filter.')
    limit=positive('limit',50)
    try:rows=[job_views.summary(job,at) for job in job_views.visible_jobs(who,scenario,at)]
    except JobSourceUnavailable:raise ApiError(503,'JOB_SOURCE_UNAVAILABLE','Job observations are unavailable.') from None
    counts={state:sum(row['status']==state for row in rows) for state in STATES}
    selected=[row for row in rows if (status is None or row['status']==status) and (execution is None or row['execution']==execution) and (worker is None or worker in row['workers'])]
    return success({'schema_version':1,'origin':'simulated','source_id':'demo-jobs-v1','snapshot_at':job_views.stamp(at),
                    'scenario':scenario,'items':selected[:limit],'status_counts':counts,'total_visible':len(rows),'filtered_count':len(selected),
                    'scope':'all_demo_jobs' if who['role']=='admin' else 'own_jobs'},partial=len(selected)>limit,warnings=['SIMULATED_TRAINING_DATA'])


@api.get('/jobs/<job_id>')
def job_detail(job_id):
    who=principal();scenario,at=options();job=get_job(who,scenario,at,job_id)
    return success({'schema_version':1,'origin':'simulated','source_id':'demo-jobs-v1','scenario':scenario,'snapshot_at':job_views.stamp(at),
                    'job':job_views.detail(job,at)},warnings=['SIMULATED_TRAINING_DATA'])


@api.get('/jobs/<job_id>/history')
def job_history(job_id):
    who=principal();scenario,at=options(['attempt','rank']);job=get_job(who,scenario,at,job_id)
    number=positive('attempt',job.attempts[-1].number if job.attempts else None,5);rank=rank_arg()
    if number is None:raise ApiError(400,'BAD_REQUEST','No training attempt recorded for this job.')
    return success({**job_views.history(job,number,rank,at),'scenario':scenario},warnings=['SIMULATED_TRAINING_DATA'])


@api.get('/jobs/<job_id>/checkpoints')
def job_checkpoints(job_id):
    who=principal();scenario,at=options();job=get_job(who,scenario,at,job_id)
    return success({'items':job_views.checkpoints(job),'job_id':job.id,'origin':'simulated','source_id':'demo-jobs-v1','snapshot_at':job_views.stamp(at)})


@api.get('/jobs/<job_id>/events')
def job_events(job_id):
    who=principal();scenario,at=options();job=get_job(who,scenario,at,job_id)
    return success({**job_views.recovery(job),'job_id':job.id,'origin':'simulated','source_id':'demo-jobs-v1','snapshot_at':job_views.stamp(at)})


@api.get('/jobs/<job_id>/logs')
def job_logs(job_id):
    who=principal();scenario,at=options(['attempt','rank','level','limit']);job=get_job(who,scenario,at,job_id)
    number=positive('attempt',job.attempts[-1].number if job.attempts else None,5);rank=rank_arg();limit=positive('limit',100,200)
    level=request.args.get('level')
    if level is not None and level not in ('INFO','WARN','ERROR'):raise ApiError(400,'BAD_REQUEST','Unknown log level.')
    attempt=next((item for item in job.attempts if item.number==number),None)
    if number is not None and attempt is None or rank is not None and (attempt is None or rank>=attempt.world_size):raise ApiError(400,'BAD_REQUEST','Unknown attempt/rank log scope.')
    records=[item for item in job.logs if item.attempt==number and (rank is None or item.rank==rank) and (level is None or item.level==level)]
    from dataclasses import asdict
    items=[{**asdict(item),'job_id':job.id,'observed_at':job_views.stamp(item.observed_at),'origin':'simulated','source_id':'demo-jobs-v1'} for item in records[-limit:]]
    return success({'schema_version':1,'job_id':job.id,'attempt':number,'rank':rank,'items':items,'truncated':len(records)>limit,
                    'origin':'simulated','source_id':'demo-jobs-v1','snapshot_at':job_views.stamp(at),'scenario':scenario},partial=len(records)>limit)


def scheduler_data(extra=()):
    if principal()['role']!='admin':raise ApiError(403,'ADMIN_REQUIRED','Demo administrator access is required for scheduler infrastructure.')
    scenario,at=options(extra)
    try:rows=job_views.decisions(scenario,at)
    except SchedulerSourceUnavailable:raise ApiError(503,'SCHEDULER_SOURCE_UNAVAILABLE','Scheduler observations are unavailable.') from None
    return scenario,at,rows


@api.get('/admin/scheduler/decisions')
def scheduler_history():
    scenario,at,rows=scheduler_data(['job_id','limit']);limit=positive('limit',50)
    job_id=request.args.get('job_id')
    if job_id is not None and job_id not in {row['job_id'] for row in rows}:raise ApiError(400,'BAD_REQUEST','Unknown scheduler job filter.')
    selected=[row for row in rows if job_id is None or row['job_id']==job_id]
    return success({'schema_version':1,'origin':'simulated','source_id':'demo-scheduler-v1','scenario':scenario,'snapshot_at':job_views.stamp(at),
                    'items':selected[:limit],'filtered_count':len(selected),'job_ids':sorted({row['job_id'] for row in rows})},
                   partial=len(selected)>limit or any(row['trace_status']=='partial' for row in selected),warnings=['SIMULATED_RECORDED_DECISIONS'])


@api.get('/admin/scheduler/decisions/<decision_id>')
def scheduler_detail(decision_id):
    scenario,at,rows=scheduler_data();item=next((row for row in rows if row['id']==decision_id),None)
    if item is None:raise ApiError(404,'NOT_FOUND','Scheduler decision not found.')
    return success({'schema_version':1,'origin':'simulated','source_id':'demo-scheduler-v1','snapshot_at':job_views.stamp(at),'scenario':scenario,'decision':item},
                   partial=item['trace_status']=='partial',warnings=['SIMULATED_RECORDED_DECISIONS'])

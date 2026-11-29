"""Owner-only actual application reads. No global administrator bypass or writes."""
import secrets
import time
from flask import current_app,request
from .api import api
from .dashboard_api import checked_args
from .responses import ApiError,success
from .application.sources import Publication,SourceUnavailable
from .application.cache import DatasetCacheAdapter
from .application.jobs import JobApplicationAdapter
from .application.artifacts import TrainingArtifactAdapter
from .application.values import text


def authorize():
    settings=current_app.config['MONITORING_SETTINGS'];config=settings.application
    if settings.mode=='demo' or not config.enabled:
        raise ApiError(503,'APPLICATION_AUTH_UNAVAILABLE','Live application data requires separately provisioned, authorized owner grants and published snapshots. Demo and infrastructure identities cannot authorize it.')
    given=request.headers.get('Authorization','').encode();owner=None
    for grant in config.grants:
        if secrets.compare_digest(given,('Bearer '+grant.token).encode()) and grant.expires_at>time.time():owner=grant.owner
    if owner is None:raise ApiError(401,'APPLICATION_AUTH_REQUIRED','A valid, unexpired application owner bearer grant is required.')
    return owner,config


def unavailable(error):
    # Code only:never expose source paths, filenames, SQL errors, tokens or other owners.
    raise ApiError(503,'APPLICATION_SOURCE_UNAVAILABLE','Published application source is unavailable or unsupported ('+error.code+').') from None


def publication(config):
    try:return Publication(config)
    except SourceUnavailable as error:unavailable(error)


def actual(data):return success(dict(data,origin='actual',observation='operator_snapshot',authorization_scope='exact_owner'))


@api.get('/live/application/session')
def application_session():
    owner,_=authorize();checked_args(set())
    return actual(dict(owner=owner,permissions=['owned_datasets','owned_jobs'],global_admin=False))


@api.get('/live/application/sources')
def application_sources():
    _,config=authorize();checked_args(set());source=publication(config);items=[]
    for kind in ('registry','jobs'):
        try:
            metadata=source.metadata(kind)
            with source.database(kind):pass
            items.append(metadata)
        except SourceUnavailable as error:items.append(dict(id=kind,status='UNAVAILABLE',reason=error.code,origin='actual'))
    return actual(dict(items=items,generation=source.generation,note='Snapshot availability, not worker connectivity or electrical power. Capture freshness is distinct from record/worker freshness.'))


@api.get('/live/application/datasets')
@api.get('/live/application/datasets/<dataset_id>')
def application_datasets(dataset_id=None):
    owner,config=authorize();checked_args(set())
    if dataset_id is not None and text(dataset_id,128) is None:raise ApiError(404,'NOT_FOUND','Dataset not found.')
    try:result=DatasetCacheAdapter(publication(config)).snapshot(owner,dataset_id)
    except SourceUnavailable as error:unavailable(error)
    if result is None:raise ApiError(404,'NOT_FOUND','Dataset not found.')
    return actual(result)


@api.get('/live/application/jobs')
def application_jobs():
    owner,config=authorize();checked_args({'status'});status=request.args.get('status')
    if status is not None and text(status,64) is None:raise ApiError(400,'BAD_REQUEST','Use a bounded recorded status filter.')
    try:result=JobApplicationAdapter(publication(config),owner).listing(status)
    except SourceUnavailable as error:unavailable(error)
    return actual(result)


@api.get('/live/application/jobs/<job_id>')
@api.get('/live/application/jobs/<job_id>/<section>')
def application_job(job_id,section='detail'):
    owner,config=authorize();checked_args(set())
    if section not in ('detail','training','checkpoints','recovery','scheduler') or text(job_id,128) is None:raise ApiError(404,'NOT_FOUND','Job not found.')
    try:
        source=publication(config);adapter=JobApplicationAdapter(source,owner)
        result=adapter.detail(job_id,section)
        if result is None:raise ApiError(404,'NOT_FOUND','Job not found.')
        if section=='training':
            # Resolve ownership before artifact catalog filtering or source path access.
            with source.database('jobs') as db:
                if adapter.owned(db,job_id) is None:raise ApiError(404,'NOT_FOUND','Job not found.')
                ranks=adapter.child(db,'job_ranks',('rank',),job_id)
                recorded={row['rank'] for row in ranks['items'] if type(row['rank']) is int}
            result['training']=TrainingArtifactAdapter(source).snapshot(owner,job_id,recorded)
    except SourceUnavailable as error:unavailable(error)
    return actual(result)

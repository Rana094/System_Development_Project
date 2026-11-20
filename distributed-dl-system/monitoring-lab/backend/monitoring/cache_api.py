"""Demo-admin cache observation APIs; no source mutation or live adapter."""
from functools import wraps
from flask import request
from .api import api
from .dashboard_api import checked_args
from .demo import snapshot_at
from .demo_auth import principal
from .cache_demo import SCENARIOS
from . import cache_views
from .responses import ApiError,success


def cache_admin(function):
    @wraps(function)
    def wrapped(*args,**kwargs):
        if principal()['role']!='admin':raise ApiError(403,'ADMIN_REQUIRED','Demo administrator access is required for cache infrastructure.')
        return function(*args,**kwargs)
    return wrapped


def options():
    checked_args(['scenario','at'])
    scenario=request.args.get('scenario','distribution')
    if scenario not in SCENARIOS:raise ApiError(400,'BAD_REQUEST','Unknown cache replay scenario.')
    return scenario,snapshot_at(request.args.get('at'))


@api.get('/admin/cache')
@cache_admin
def cache_snapshot():
    data=cache_views.summary(cache_views.snapshot(*options()))
    partial=data['application']['registry_status']!='available' or any(row['unknown_workers'] for row in data['application']['datasets'])
    return success(data,partial=bool(partial),warnings=data['warnings'])


@api.get('/admin/cache/datasets/<dataset_id>')
@cache_admin
def cache_dataset(dataset_id):
    data=cache_views.snapshot(*options())
    if data['application']['registry_status']!='available':raise ApiError(503,'CACHE_REGISTRY_UNAVAILABLE','Cache registry unavailable. Dataset coverage is unknown.')
    dataset=next((row for row in data['application']['datasets'] if row['id']==dataset_id),None)
    if dataset is None:raise ApiError(404,'NOT_FOUND','Dataset not found in this cache replay.')
    return success({'schema_version':1,'origin':'simulated','source_id':'demo-cache-v1','snapshot_at':data['snapshot_at'],
                    'scenario':data['scenario'],'dataset':dataset},partial=bool(dataset['unknown_workers']),warnings=['SIMULATED_CACHE_DATA'])

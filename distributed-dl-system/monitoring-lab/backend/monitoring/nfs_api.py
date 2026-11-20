"""Admin-only NFS schemas/replay. Live mode fails before any collector is built."""
from functools import wraps

from flask import request

from .api import api
from .dashboard_api import checked_args
from .demo import parse_time, snapshot_at
from .demo_auth import principal
from .nfs_demo import MOUNTS, SCENARIOS
from .nfs_schema import COUNTER_UNITS, METRICS
from . import nfs_views
from .responses import ApiError, success


def admin_required(function):
    @wraps(function)
    def wrapped(*args, **kwargs):
        if principal()['role'] != 'admin':
            raise ApiError(403, 'ADMIN_REQUIRED', 'Demo administrator access is required for NFS infrastructure.')
        return function(*args, **kwargs)
    return wrapped


def options(extra=()):
    checked_args(['scenario', 'worker_id', 'mount_id', 'state', 'step_seconds', *extra])
    scenario = request.args.get('scenario', 'healthy')
    if scenario not in SCENARIOS:
        raise ApiError(400, 'BAD_REQUEST', 'Unknown NFS replay scenario.')
    filters = {key: request.args[key] for key in ('worker_id','mount_id','state') if key in request.args}
    choices = {'worker_id': {'pi01','pi02','pi03'}, 'mount_id': {mount.mount_id for mount in MOUNTS}, 'state': {'mounted','unavailable'}}
    if any(value not in choices[key] for key, value in filters.items()):
        raise ApiError(400, 'BAD_REQUEST', 'Unknown NFS mount filter.')
    raw = request.args.get('step_seconds', '5')
    if len(raw) > 4 or not raw.isascii() or not raw.isdigit() or not 5 <= int(raw) <= 3600:
        raise ApiError(400, 'BAD_REQUEST', 'NFS step must be 5–3600 seconds.')
    return scenario, filters, int(raw)


@api.get('/admin/nfs')
@admin_required
def nfs_snapshot():
    scenario, filters, step = options(['at'])
    data = nfs_views.snapshot(scenario, snapshot_at(request.args.get('at')), step, filters)
    return success(data, partial=any(metric['dimensions']['covered_mounts'] < metric['dimensions']['selected_mounts'] for metric in data['summary']['metrics'].values()), warnings=['SIMULATED_NFS_CLIENT_DATA', 'SERVER_COUNTERS_NOT_MEASURED'])


@api.get('/admin/nfs/history')
@admin_required
def nfs_history():
    scenario, filters, step = options(['from', 'to'])
    if not all(key in request.args for key in ('from','to')):
        raise ApiError(400, 'BAD_REQUEST', 'NFS history requires from/to timestamps.')
    start, end = parse_time(request.args['from']), parse_time(request.args['to'])
    # Reuse replay age/future validation but retain the requested timestamp exactly.
    snapshot_at(request.args['from']); snapshot_at(request.args['to'])
    if not 0 < end-start <= 86400 or (end-start)//step+1 > 1000:
        raise ApiError(400, 'BAD_REQUEST', 'NFS history supports 24-hour windows and at most 1000 points per series.')
    return success(nfs_views.history(scenario, start, end, step, filters), warnings=['SIMULATED_NFS_CLIENT_DATA'])


@api.get('/admin/nfs/schema')
@admin_required
def nfs_schema():
    checked_args([])
    return success({'schema_version': 1, 'scope': 'client_mount', 'counter_encoding': 'unsigned decimal string or null',
                    'counter_units': COUNTER_UNITS, 'derived_metrics': {name: {'unit': unit, 'meaning': label} for name, (unit,label) in METRICS.items()},
                    'collector_interface': 'NfsCollector.sample(requested_at) -> tuple[NfsSample, ...]',
                    'live_collector_available': False,
                    'semantics': {'payload': 'NFS READ/WRITE payload, not Ethernet or application syscalls',
                                  'rtt': 'delta RTT microseconds / delta RTT observations / 1000000',
                                  'retries': 'delta transmissions minus delta completed operations from the same cohort',
                                  'retry_fraction': '100 * extra transmissions / all transmissions; not retries per operation',
                                  'resets': 'Changed scope/epoch, decreases, missing baselines and gaps produce nulls'}})

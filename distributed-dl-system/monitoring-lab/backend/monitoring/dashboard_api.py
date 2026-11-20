"""Bounded, demo-only projections under the Phase 0 monitoring namespace."""
from flask import request

from .api import api
from . import demo, demo_auth
from .responses import ApiError, success

api.add_url_rule('/auth/session', 'demo_session', demo_auth.bootstrap, methods=['GET'])
api.add_url_rule('/auth/login', 'demo_login', demo_auth.login, methods=['POST'])
api.add_url_rule('/auth/logout', 'demo_logout', demo_auth.logout, methods=['POST'])


def checked_args(allowed):
    if set(request.args) - set(allowed) or any(len(request.args.getlist(key)) != 1 for key in request.args):
        raise ApiError(400, 'BAD_REQUEST', 'Unsupported or repeated query parameter.')


@api.get('/overview')
@demo_auth.demo_required
def overview():
    checked_args(['at'])
    return success(demo.overview(demo_auth.principal(), demo.snapshot_at(request.args.get('at'))),
                   partial=True, warnings=['SIMULATED_DATA', 'PARTIAL_FRESH_COVERAGE'])


@api.get('/nodes')
@demo_auth.demo_required
def nodes():
    checked_args(['at'])
    at = demo.snapshot_at(request.args.get('at'))
    return success({'items': [demo.node(worker, at) for worker in demo.NODES], 'snapshot_at': demo.stamp(at), 'origin': 'simulated'})


@api.get('/nodes/<worker>')
@demo_auth.demo_required
def inspector(worker):
    checked_args(['at'])
    return success(demo.inspector(worker, demo_auth.principal(), demo.snapshot_at(request.args.get('at'))))


@api.get('/metrics/history')
@demo_auth.demo_required
def history():
    checked_args(['name', 'scope', 'entity_id', 'from', 'to', 'step_seconds', 'source_id', 'origin'])
    if not all(key in request.args for key in ['name', 'scope', 'entity_id', 'from', 'to']):
        raise ApiError(400, 'BAD_REQUEST', 'Metric, scope, entity and from/to timestamps are required.')
    start, end = demo.parse_time(request.args['from']), demo.parse_time(request.args['to'])
    raw_step = request.args.get('step_seconds', '5')
    if len(raw_step) > 4 or not raw_step.isascii() or not raw_step.isdigit() or not 5 <= int(raw_step) <= 3600:
        raise ApiError(400, 'BAD_REQUEST', 'step_seconds must be an integer from 5 to 3600.')
    step = int(raw_step)
    now = demo.time.time()
    if not 0 < end - start <= 86400 or start < now - 30*86400 or end > now+5:
        raise ApiError(400, 'BAD_REQUEST', 'History range exceeds the supported time bounds.')
    if (end-start)/step + 1 > 2000:
        raise ApiError(400, 'BAD_REQUEST', 'Limit history to 2000 points per series.')
    if request.args.get('source_id', 'demo-v1') != 'demo-v1' or request.args.get('origin', 'simulated') not in ('simulated', 'actual', 'unknown'):
        raise ApiError(400, 'BAD_REQUEST', 'Unknown metric source or origin.')
    result = demo.history(request.args['name'], request.args['scope'], request.args['entity_id'], start, end, step)
    if request.args.get('origin', 'simulated') != 'simulated':
        result['items'] = []
    return success(result, partial=result['scope'] == 'cluster', warnings=['SIMULATED_DATA'])


@api.get('/metrics/latest')
@demo_auth.demo_required
def latest():
    checked_args(['name', 'scope', 'entity_id', 'at'])
    name, scope, entity = (request.args.get(key) for key in ['name', 'scope', 'entity_id'])
    at = demo.snapshot_at(request.args.get('at'))
    if scope == 'node' and name in demo.UNITS:
        value = demo.node(demo.node_id(entity), at)['metrics'][name]
    elif scope == 'cluster' and entity == 'cluster' and name in demo.CLUSTER_NAMES:
        value = demo.cluster_metric(name, at, at)
    else:
        raise ApiError(400, 'BAD_REQUEST', 'Unknown metric, scope or entity.')
    return success({'items': [value], 'snapshot_at': demo.stamp(at)})

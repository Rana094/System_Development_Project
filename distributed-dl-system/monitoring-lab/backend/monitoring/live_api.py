"""Independent actual-metric authorization; demo cookies never authorize live reads."""
import secrets
from flask import current_app,request
from .api import api
from .dashboard_api import checked_args
from .responses import ApiError,success
from .live_config import NODES
from .live_adapters import UNITS
from .nfs_schema import METRICS


def authorize(admin=False):
    settings=current_app.config['MONITORING_SETTINGS'];config=settings.live
    if settings.mode=='demo' or not config.admin_token:raise ApiError(503,'LIVE_DISABLED','Configure independent live sources and monitoring tokens outside demo mode.')
    authorization=request.headers.get('Authorization','').encode()
    role='admin' if secrets.compare_digest(authorization,('Bearer '+config.admin_token).encode()) else 'student' if config.student_token and secrets.compare_digest(authorization,('Bearer '+config.student_token).encode()) else None
    if not role:raise ApiError(401,'LIVE_AUTH_REQUIRED','An independent monitoring bearer token is required. Demo identity is not live authorization.')
    if admin and role!='admin':raise ApiError(403,'ADMIN_REQUIRED','Actual node and NFS details require monitoring administrator access.')
    return role


def runtime():return current_app.extensions['live_runtime']


@api.get('/live/session')
def live_session():
    role=authorize();checked_args(set())
    return success(dict(role=role,origin='actual',permissions=['aggregate_capacity',*(['nodes','nfs','collectors','history'] if role=='admin' else [])]))


@api.get('/live/overview')
def live_overview():
    authorize();checked_args(set());return success(runtime().overview())


@api.get('/live/nodes')
def live_nodes():
    authorize(True);checked_args(set());return success(dict(origin='actual',items=[runtime().node(node) for node in NODES]))


@api.get('/live/nodes/<node>')
def live_node(node):
    authorize(True);checked_args(set())
    if node not in NODES:raise ApiError(404,'NOT_FOUND','Unknown configured node identity.')
    return success(runtime().node(node))


@api.get('/live/nfs')
def live_nfs():
    authorize(True);checked_args({'node_id'});node=request.args.get('node_id')
    if node is not None and node not in NODES:raise ApiError(400,'BAD_REQUEST','Unknown worker filter.')
    nodes=[runtime().node(name) for name in ([node] if node else NODES)]
    return success(dict(origin='actual',role='client',nodes=[dict(id=row['id'],status=row['status'],catalog_status=row['nfs_catalog_status']) for row in nodes],
                        mounts=[mount for row in nodes for mount in row['nfs']],server_metrics_available=False,
                        note='Servers are discovered from client mount metadata or configured display aliases, never assumed Pi roles. Mount presence is not an I/O health check.'))


@api.get('/live/collectors')
def live_collectors():
    authorize(True);checked_args(set())
    return success(dict(origin='actual',items=[dict(node_id=node,sources=runtime().node(node)['sources']) for node in NODES],
                        polling_enabled=runtime().enabled,power_control=False))


@api.get('/live/history')
def live_history():
    authorize(True);checked_args({'node_id','metric','mount_id','limit'})
    node=request.args.get('node_id');name=request.args.get('metric');mount=request.args.get('mount_id','');raw=request.args.get('limit','120')
    if node not in NODES or name not in {*UNITS,*METRICS} or len(mount)>256 or not raw.isascii() or not raw.isdigit() or len(raw)>3 or not 1<=int(raw)<=360:raise ApiError(400,'BAD_REQUEST','Use a known node/metric and history limit1–360.')
    if (name in METRICS)!=bool(mount):raise ApiError(400,'BAD_REQUEST','NFS history requires mount identity; node history must not set one.')
    return success(runtime().history(node,name,mount,int(raw)))

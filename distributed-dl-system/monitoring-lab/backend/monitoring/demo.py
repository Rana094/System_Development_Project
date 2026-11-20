"""Pure deterministic replay. No files, sockets, subprocesses, RNG or worker imports."""
from datetime import datetime, timezone
import math
import time

from .responses import ApiError

GIB = 1024 ** 3
NODES = ('pi01', 'pi02', 'pi03')
SOURCE = {'id': 'demo-v1', 'adapter': 'demo', 'schema_version': '1', 'source_mode': 'demo'}
UNITS = {'node.cpu.utilization': 'percent', 'node.memory.utilization': 'percent',
         'node.memory.total': 'bytes', 'node.memory.used': 'bytes', 'node.memory.available': 'bytes',
         'node.disk.root.utilization': 'percent', 'node.disk.root.total': 'bytes',
         'node.disk.root.free': 'bytes', 'node.network.rx_rate': 'bits/second',
         'node.network.tx_rate': 'bits/second', 'node.temperature': 'Celsius'}
CLUSTER_NAMES = ('cluster.cpu.utilization', 'cluster.memory.utilization',
                 'cluster.network.rx_rate', 'cluster.network.tx_rate')


def stamp(value):
    return datetime.fromtimestamp(value, timezone.utc).isoformat(timespec='seconds').replace('+00:00', 'Z')


def parse_time(value):
    try:
        parsed = datetime.fromisoformat(value.replace('Z', '+00:00'))
        if parsed.tzinfo is None:
            raise ValueError
        result = parsed.timestamp()
        if not 0 <= result <= 253402300799:
            raise ValueError
        return result
    except (ValueError, TypeError, AttributeError, OverflowError):
        raise ApiError(400, 'BAD_REQUEST', 'Use a valid timestamp with a timezone.') from None


def snapshot_at(value=None):
    now = time.time()
    if value is None:
        return math.floor(now / 5) * 5
    timestamp = parse_time(value)
    if timestamp > now + 5 or timestamp < now - 30 * 86400:
        raise ApiError(400, 'BAD_REQUEST', 'Snapshot must be within the past 30 days.')
    return math.floor(timestamp / 5) * 5


def node_id(value):
    if value not in NODES:
        raise ApiError(404, 'NOT_FOUND', 'Worker not found.')
    return value


def raw_values(worker, at):
    index = NODES.index(worker)
    phase = at / 180 + index * 1.7
    cpu = round(43 + index * 9 + 15 * math.sin(phase) + 4 * math.cos(at / 43), 2)
    ram = round(38 + index * 7 + 7 * math.sin(phase / 3), 2)
    disk = 43 + index * 12
    used = round(8 * GIB * ram / 100)
    return {'node.cpu.utilization': cpu, 'node.memory.utilization': ram,
            'node.memory.total': 8 * GIB, 'node.memory.used': used, 'node.memory.available': 8 * GIB - used,
            'node.disk.root.utilization': disk, 'node.disk.root.total': 64 * GIB,
            'node.disk.root.free': round(64 * GIB * (1 - disk / 100)),
            'node.network.rx_rate': round((18 + index * 4 + 9 * math.sin(phase / 2)) * 1e6),
            'node.network.tx_rate': round((4 + index * 2 + 3 * math.sin(phase / 2 + 1)) * 1e6),
            'node.temperature': None if worker == 'pi02' else round(43 + cpu * .16, 1)}


def metric(name, value, at, anchor, *, status=None, flags=(), scope='node', entity='pi01', derived=False):
    unit = UNITS.get(name, 'percent' if 'utilization' in name else 'bits/second')
    missing = value is None
    return {'name': name, 'kind': 'gauge', 'unit': unit, 'value': value, 'scope': scope, 'entity_id': entity,
            'dimensions': {}, 'origin': 'simulated', 'calculation': 'derived' if derived else 'observed',
            'status': status or ('unavailable' if missing else 'stale' if anchor - at > 15 else 'fresh'),
            'source': dict(SOURCE), 'observed_at': None if missing else stamp(at), 'collected_at': stamp(anchor),
            'age_seconds': None if missing else max(0, anchor - at), 'stale_after_seconds': 15,
            'window_seconds': 5, 'reset_id': None, 'input_sample_ids': [], 'quality_flags': list(flags)}


def node(worker, anchor):
    node_id(worker)
    state = {'pi01': 'online', 'pi02': 'stale', 'pi03': 'offline'}[worker]
    observed = anchor - {'pi01': 0, 'pi02': 90, 'pi03': 300}[worker]
    values = raw_values(worker, observed)
    samples = {name: metric(name, None if state == 'offline' else value, observed, anchor, entity=worker,
                           flags=['worker_offline'] if state == 'offline' else ['missing_sensor'] if value is None else [])
               for name, value in values.items()}
    return {'id': worker, 'model': 'Raspberry Pi 5 · demo fixture', 'architecture': 'aarch64 (simulated)',
            'cpu_cores': 4, 'memory_bytes': 8 * GIB, 'state': state,
            'allocation_state': 'UNKNOWN' if state == 'offline' else 'BUSY',
            'last_seen_at': stamp(observed), 'snapshot_at': stamp(anchor),
            'origin': 'simulated', 'source': dict(SOURCE), 'metrics': samples}


def jobs(who, anchor, worker=None):
    rows = [dict(id='demo-job-101', name='Image classifier', owner='demo-student', state='RUNNING', node_id='pi01'),
            dict(id='demo-job-102', name='Distributed experiment', owner='demo-peer', state='RUNNING', node_id='pi02'),
            dict(id='demo-job-103', name='Checkpoint example', owner='demo-student', state='QUEUED', node_id=None),
            dict(id='demo-job-104', name='Model comparison', owner='demo-peer', state='QUEUED', node_id=None)]
    return [{**row, 'origin': 'simulated', 'observed_at': stamp(anchor)} for row in rows
            if (who['role'] == 'admin' or row['owner'] == who['owner']) and (worker is None or row['node_id'] == worker)]


def events(who, anchor):
    records = [dict(id='offline-pi03', node_id='pi03', owner=None, level='warning', message='pi03 stopped reporting in this replay.', age=300),
               dict(id='stale-pi02', node_id='pi02', owner=None, level='warning', message='pi02 resource observations are delayed.', age=90),
               dict(id='start-101', node_id='pi01', owner='demo-student', level='info', message='Image classifier is running on pi01.', age=60),
               dict(id='start-102', node_id='pi02', owner='demo-peer', level='info', message='Distributed experiment started on pi02.', age=150)]
    return [{k: v for k, v in {**row, 'observed_at': stamp(anchor-row['age']), 'origin': 'simulated'}.items() if k not in ('age', 'owner')}
            for row in sorted(records, key=lambda r: r['age']) if who['role'] == 'admin' or row['owner'] in (None, who['owner'])]


def cluster_metric(name, at, anchor):
    # Only pi01 has fresh current coverage in this replay; never add offline/stale as zeros.
    source_name = name.replace('cluster.', 'node.', 1)
    value = raw_values('pi01', at)[source_name]
    result = metric(name, value, at, anchor, scope='cluster', entity='cluster', derived=True,
                    flags=['partial_coverage', 'fresh_pi01_only'])
    result['dimensions'] = {'covered_nodes': 1, 'configured_nodes': 3}
    result['input_sample_ids'] = [f'demo-v1:pi01:{source_name}:{int(at)}']
    return result


def overview(who, anchor):
    visible_jobs = jobs(who, anchor)
    return {'snapshot_at': stamp(anchor), 'origin': 'simulated', 'source': dict(SOURCE),
            'nodes': [node(worker, anchor) for worker in NODES],
            'summary': {'configured_workers': 3, 'online_workers': 2, 'offline_workers': 1,
                        'stale_workers': 1, 'fresh_workers': 1,
                        'running_jobs': sum(row['state'] == 'RUNNING' for row in visible_jobs),
                        'queued_jobs': sum(row['state'] == 'QUEUED' for row in visible_jobs),
                        'job_scope': 'cluster' if who['role'] == 'admin' else 'own',
                        'metrics': {name: cluster_metric(name, anchor, anchor) for name in CLUSTER_NAMES}},
            'recent_events': events(who, anchor), 'jobs': visible_jobs}


def inspector(worker, who, anchor):
    current = node(worker, anchor)
    admin, offline = who['role'] == 'admin', current['state'] == 'offline'
    observed = anchor - (90 if worker == 'pi02' else 0)
    record = {'origin': 'simulated', 'observed_at': stamp(observed),
              'status': 'stale' if worker == 'pi02' else 'fresh', 'demo_only': True}
    cpu = current['metrics']['node.cpu.utilization']['value']
    processes = [] if offline else [dict(record, pid=4101, name='python · demo trainer', cpu_percent=round(cpu * .8, 2), memory_bytes=512 * 1024**2),
                                   dict(record, pid=4000, name='Flask · demo agent', cpu_percent=round(cpu * .1, 2), memory_bytes=64 * 1024**2)]
    storage = [] if offline else [dict(record, filesystem='Root filesystem', mount='/', total_bytes=64*GIB,
                                     free_bytes=current['metrics']['node.disk.root.free']['value'])]
    nfs = [] if offline else [dict(record, mount='/srv/mlnfs/inputs', state='mounted', protocol='NFS 4.1',
                                  options='ro,nosuid,nodev,noexec', io_status='untested')]
    logs = [] if offline else [dict(record, id=f'{worker}-{i}', observed_at=stamp(observed-i*15), level='INFO',
                                   message=f'[DEMO] {worker}: '+message) for i, message in enumerate(
                                       ['Resource snapshot recorded.', 'Synthetic training process is active.', 'No real worker was contacted.'])]
    return {'node': current, 'snapshot_at': stamp(anchor), 'origin': 'simulated',
            'processes': processes if admin else None, 'storage': storage if admin else None,
            'nfs_mounts': nfs if admin else None, 'logs': logs if admin else None,
            'jobs': jobs(who, anchor, worker), 'job_scope': 'cluster' if admin else 'own',
            'restricted_sections': [] if admin else ['processes', 'storage', 'nfs', 'logs'],
            'detail_state': 'unavailable' if offline else 'stale' if worker == 'pi02' else 'fresh'}


def history(name, scope, entity, start, end, step):
    if scope == 'node':
        node_id(entity)
        if name not in UNITS:
            raise ApiError(400, 'BAD_REQUEST', 'Unknown node metric name.')
    elif scope != 'cluster' or entity != 'cluster' or name not in CLUSTER_NAMES:
        raise ApiError(400, 'BAD_REQUEST', 'Unknown metric scope or entity.')
    items = []
    # Anchor to the requested end so the final chart point matches the snapshot.
    point = end - math.floor((end-start) / step) * step
    while point <= end:
        if scope == 'cluster':
            item = cluster_metric(name, point, end)
        else:
            gap = (entity == 'pi03' and point > end - 300) or (entity == 'pi02' and point > end - 90)
            value = None if gap else raw_values(entity, point)[name]
            flags = ['history_gap'] if gap else ['historical_sample']
            if name == 'node.temperature' and entity == 'pi02':
                flags.append('missing_sensor')
            item = metric(name, value, point, end, entity=entity, flags=flags,
                          status='stale' if gap and entity == 'pi02' else None)
        item['sample_at'] = stamp(point)
        items.append(item)
        point += step
    return {'items': items, 'name': name, 'scope': scope, 'entity_id': entity, 'origin': 'simulated',
            'from': stamp(start), 'to': stamp(end), 'step_seconds': step, 'aggregation': 'sample',
            'snapshot_at': stamp(end), 'coverage': {'fresh_workers': 1, 'configured_workers': 3} if scope == 'cluster' else None}

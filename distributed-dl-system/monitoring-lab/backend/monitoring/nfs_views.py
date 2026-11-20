"""Demo NFS projections: mount scope first, explicitly covered aggregates second."""
from dataclasses import asdict
from datetime import datetime, timezone

from .nfs_counters import aggregate_windows, derive_window
from .nfs_demo import DemoNfsCollector, MOUNTS, SCENARIOS
from .nfs_schema import COUNTER_UNITS, METRICS


def stamp(at):
    return datetime.fromtimestamp(at, timezone.utc).isoformat(timespec='microseconds').replace('+00:00', 'Z')


def windows(collector, at, step, mount_ids):
    previous = {sample.mount.mount_id: sample for sample in collector.sample(at-step)}
    return [derive_window(previous.get(sample.mount.mount_id), sample, max_gap_seconds=2*step)
            for sample in collector.sample(at) if sample.mount.mount_id in mount_ids]


def as_metric(name, value, at, anchor, *, mount_ids, flags=(), epoch=None, step=5, covered=None, input_ids=None):
    count = len(mount_ids)
    return {'name': name, 'kind': 'gauge', 'unit': METRICS[name][0], 'value': value,
            'scope': 'mount' if count == 1 else 'nfs_selection', 'entity_id': mount_ids[0] if count == 1 else 'nfs-selection',
            'dimensions': {'mount_ids': mount_ids, 'covered_mounts': covered if covered is not None else int(value is not None), 'selected_mounts': count},
            'origin': 'simulated', 'calculation': 'derived',
            'status': 'unavailable' if value is None else 'stale' if anchor-at > 15 else 'fresh',
            'source': {'id': 'demo-nfs-v1', 'adapter': 'demo_nfs', 'schema_version': '1', 'source_mode': 'demo'},
            'observed_at': None if value is None else stamp(at), 'sample_at': stamp(at), 'collected_at': stamp(anchor),
            'age_seconds': None if value is None else anchor-at, 'stale_after_seconds': 15,
            'window_seconds': step, 'reset_id': epoch, 'input_sample_ids': input_ids if input_ids is not None else [f'demo-nfs-v1:{epoch}:{identity}:{stamp(at-step)}:{stamp(at)}' for identity in mount_ids],
            'quality_flags': list(flags)}


def mount_health(window):
    if window.current.state == 'unavailable':
        return 'unavailable'
    if window.values['nfs.rpc.rtt'] is not None and window.values['nfs.rpc.rtt'] > .1:
        return 'degraded'
    if window.values['nfs.rpc.retransmission_ratio'] is not None and window.values['nfs.rpc.retransmission_ratio'] > 5:
        return 'degraded'
    if any(value is None for value in window.values.values()):
        return 'unknown'
    return 'healthy'


def selection(collector, at, filters):
    return [sample.mount.mount_id for sample in collector.sample(at)
            if (not filters.get('worker_id') or sample.mount.worker_id == filters['worker_id'])
            and (not filters.get('mount_id') or sample.mount.mount_id == filters['mount_id'])
            and (not filters.get('state') or sample.state == filters['state'])]


def aggregate_metrics(items, at, anchor, step):
    ids = [window.current.mount.mount_id for window in items]
    values = aggregate_windows(items)
    return {name: as_metric(name, row['value'], at, anchor, mount_ids=ids, flags=row['quality_flags'],
                            step=step, epoch=items[0].current.epoch if len(items)==1 else None,
                            covered=row['covered_mounts'], input_ids=[f'{item.current.source_id}:{item.current.epoch}:{item.current.mount.mount_id}:{stamp(at-step)}:{stamp(at)}' for item in items]) for name, row in values.items()}


def snapshot(scenario, at, step, filters):
    collector = DemoNfsCollector(scenario, at)
    ids = selection(collector, at, filters)
    items = windows(collector, at, step, ids)
    mounts = []
    for window in items:
        sample = window.current
        mounts.append({**asdict(sample.mount), 'role': 'client', 'state': sample.state,
                       'health': mount_health(window), 'origin': 'simulated', 'observed_at': stamp(sample.observed_at),
                       'counter_epoch': sample.epoch, 'counters': sample.document()['counters'],
                       'metrics': {name: as_metric(name, value, at, at, mount_ids=[sample.mount.mount_id],
                                                 flags=window.flags[name], epoch=sample.epoch, step=step)
                                   for name, value in window.values.items()}})
    healths = [row['health'] for row in mounts]
    health = ('unknown' if not healths else 'unavailable' if all(value == 'unavailable' for value in healths)
              else 'degraded' if any(value in ('degraded', 'unavailable') for value in healths)
              else 'unknown' if 'unknown' in healths else 'healthy')
    server = {'id': 'demo-nfs-server', 'name': 'Demo NFS server', 'role': 'server', 'origin': 'simulated',
              'server_metrics_available': False, 'status': 'not_measured',
              'exports': [{'path': '/demo/inputs', 'access': 'ro'}, {'path': '/demo/scratch', 'access': 'rw'}],
              'note': 'Topology metadata only. Health and charts are client observations, not a server probe.'}
    return {'schema_version': 1, 'origin': 'simulated', 'source_id': 'demo-nfs-v1', 'snapshot_at': stamp(at),
            'scenario': scenario, 'scenario_label': SCENARIOS[scenario], 'scenarios': SCENARIOS,
            'role': 'client', 'window_seconds': step, 'filters': filters, 'mount_catalog': [asdict(mount) for mount in MOUNTS],
            'mounts': mounts, 'server': server,
            'summary': {'health': health, 'scope': 'selected_client_mounts', 'configured_mounts': len(MOUNTS),
                        'selected_mounts': len(mounts), 'mounted': sum(row['state']=='mounted' for row in mounts),
                        'unavailable': sum(row['state']=='unavailable' for row in mounts),
                        'missing_rpc_mounts': sum(any(row['counters'][key] is None for key in COUNTER_UNITS if key.startswith('rpc_')) for row in mounts),
                        'metrics': aggregate_metrics(items, at, at, step)},
            'worker_comparison': [{'worker_id': worker, 'role': 'client', 'origin': 'simulated',
                                   'selected_mounts': sum(item.current.mount.worker_id == worker for item in items),
                                   'metrics': aggregate_metrics([item for item in items if item.current.mount.worker_id == worker], at, at, step)}
                                  for worker in ('pi01', 'pi02', 'pi03')],
            'topology': {'server': server, 'clients': [{'id': worker, 'role': 'client', 'origin': 'simulated'} for worker in ('pi01','pi02','pi03')],
                         'edges': [{'mount_id': row['mount_id'], 'client_id': row['worker_id'], 'server_id': row['server_id'],
                                    'export': row['export'], 'access': row['access'], 'state': row['state'], 'health': row['health']} for row in mounts]}}


def history(scenario, start, end, step, filters):
    collector = DemoNfsCollector(scenario, end)
    ids = selection(collector, end, filters)
    series = {name: [] for name in METRICS}
    point = end - int((end-start)//step)*step
    while point <= end:
        items = windows(collector, point, step, ids)
        metrics = aggregate_metrics(items, point, end, step)
        # Preserve why a selected mount did not contribute; coverage alone is insufficient.
        for name, metric in metrics.items():
            metric['quality_flags'] = sorted(set(metric['quality_flags'] + [flag for item in items for flag in item.flags[name]]))
            series[name].append(metric)
        point += step
    return {'schema_version': 1, 'source_id': 'demo-nfs-v1', 'origin': 'simulated', 'role': 'client',
            'scenario': scenario, 'snapshot_at': stamp(end), 'from': stamp(start), 'to': stamp(end),
            'step_seconds': step, 'mount_ids': ids, 'aggregation': 'sum_rates_weighted_rtt',
            'series': [{'name': name, 'scope': 'mount' if len(ids)==1 else 'nfs_selection',
                        'entity_id': ids[0] if len(ids)==1 else 'nfs-selection', 'origin': 'simulated',
                        'from': stamp(start), 'to': stamp(end), 'step_seconds': step, 'items': items}
                       for name, items in series.items()]}

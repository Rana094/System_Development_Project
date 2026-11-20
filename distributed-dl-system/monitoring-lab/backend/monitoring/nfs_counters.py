"""Reset-aware counter deltas and weighted aggregation. No I/O or collectors."""
from dataclasses import dataclass

from .nfs_schema import METRICS, NfsSample


@dataclass(frozen=True)
class NfsWindow:
    current: NfsSample
    elapsed: float | None
    values: dict
    flags: dict
    deltas: dict


def derive_window(previous: NfsSample | None, current: NfsSample, *, max_gap_seconds=7200):
    values = {name: None for name in METRICS}
    flags = {name: [] for name in METRICS}
    deltas = {}
    elapsed = None if previous is None else current.observed_at - previous.observed_at
    common = None
    if previous is None:
        common = 'no_baseline'
    elif previous.mount != current.mount or previous.source_id != current.source_id or previous.origin != current.origin:
        common = 'scope_changed'
    elif elapsed <= 0:
        common = 'non_increasing_timestamp'
    elif elapsed > max_gap_seconds:
        common = 'sample_gap'
    elif previous.epoch != current.epoch:
        common = 'counter_reset'
    elif current.state != 'mounted' or previous.state != 'mounted':
        common = 'mount_unavailable'
    if common:
        return NfsWindow(current, elapsed, values, {name: [common] for name in METRICS}, deltas)

    reasons = {}
    for key in current.counters:
        old, new = previous.counters[key], current.counters[key]
        if old is None or new is None:
            deltas[key], reasons[key] = None, 'missing_counter'
        elif new < old:
            deltas[key], reasons[key] = None, 'counter_reset'
        else:
            deltas[key] = new - old

    def assign(name, keys, calculate):
        missing = [reasons[key] for key in keys if key in reasons]
        if missing:
            flags[name] = sorted(set(missing))
        else:
            values[name] = calculate(*(deltas[key] for key in keys))

    assign('nfs.read.payload_rate', ['read_payload_bytes_total'], lambda value: value / elapsed)
    assign('nfs.write.payload_rate', ['write_payload_bytes_total'], lambda value: value / elapsed)
    assign('nfs.rpc.operations_rate', ['rpc_operations_total'], lambda value: value / elapsed)
    assign('nfs.rpc.rtt', ['rpc_rtt_microseconds_total', 'rpc_rtt_observations_total'],
           lambda duration, count: duration / 1e6 / count if count else None)
    assign('nfs.rpc.retransmissions_rate', ['rpc_transmissions_total', 'rpc_operations_total'],
           lambda transmissions, operations: (transmissions - operations) / elapsed if transmissions >= operations else None)
    assign('nfs.rpc.retransmission_ratio', ['rpc_transmissions_total', 'rpc_operations_total'],
           lambda transmissions, operations: 100 * (transmissions - operations) / transmissions if transmissions and transmissions >= operations else None)
    if deltas.get('rpc_transmissions_total') is not None and deltas.get('rpc_operations_total') is not None and deltas['rpc_transmissions_total'] < deltas['rpc_operations_total']:
        for name in ('nfs.rpc.retransmissions_rate', 'nfs.rpc.retransmission_ratio'):
            flags[name] = ['invalid_counter_relation']
    for name, value in values.items():
        if value is None and not flags[name]:
            flags[name] = ['no_activity']
    return NfsWindow(current, elapsed, values, flags, deltas)


def aggregate_windows(windows):
    """Never sum/average per-mount means. Exclude missing values with coverage."""
    if len({window.current.mount.mount_id for window in windows}) != len(windows):
        raise ValueError('Duplicate mount cannot be aggregated')
    if windows and len({(window.current.observed_at, window.elapsed, window.current.origin, window.current.source_id) for window in windows}) != 1:
        raise ValueError('Aggregate only matching timestamp/window/source samples')
    result = {}
    for name in METRICS:
        valid = [window for window in windows if window.values[name] is not None]
        value = None
        if valid:
            if name == 'nfs.rpc.rtt':
                count = sum(window.deltas['rpc_rtt_observations_total'] for window in valid)
                value = sum(window.deltas['rpc_rtt_microseconds_total'] for window in valid) / 1e6 / count if count else None
            elif name == 'nfs.rpc.retransmission_ratio':
                transmissions = sum(window.deltas['rpc_transmissions_total'] for window in valid)
                extras = sum(window.deltas['rpc_transmissions_total'] - window.deltas['rpc_operations_total'] for window in valid)
                value = extras * 100 / transmissions if transmissions else None
            else:
                value = sum(window.values[name] for window in valid)
        result[name] = {'value': value, 'covered_mounts': len(valid), 'selected_mounts': len(windows),
                        'quality_flags': (['partial_coverage'] if len(valid) != len(windows) else []) + (['no_observations'] if value is None else [])}
    return result

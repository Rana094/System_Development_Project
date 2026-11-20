"""Deterministic cumulative NFS fixtures. No mount, procfs, socket or NIC reads."""
import math

from .nfs_schema import COUNTER_UNITS, NfsMount, NfsSample

SCENARIOS = {
    'healthy': 'Healthy mounts', 'slow_server': 'Slow NFS server',
    'retransmission_spike': 'NFS retransmission spike', 'unavailable_mount': 'Unavailable mount',
    'missing_rpc': 'Missing RPC metrics', 'counter_reset': 'Counter reset / remount',
}
MOUNTS = (
    NfsMount('pi01-inputs', 'pi01', 'demo-nfs-server', '/demo/inputs', '/srv/demo-nfs/inputs', 'demo-pi01'),
    NfsMount('pi02-inputs', 'pi02', 'demo-nfs-server', '/demo/inputs', '/srv/demo-nfs/inputs', 'demo-pi02'),
    NfsMount('pi03-inputs', 'pi03', 'demo-nfs-server', '/demo/inputs', '/srv/demo-nfs/inputs', 'demo-pi03'),
    NfsMount('pi01-scratch', 'pi01', 'demo-nfs-server', '/demo/scratch', '/srv/demo-nfs/scratch', 'demo-pi01', access='rw'),
)
REFERENCE = 1577836800  # Fixed demo epoch, 2020-01-01 UTC.


def cumulative(rate, elapsed, phase):
    return round(rate * elapsed + rate * .12 * 90 * (math.cos(phase) - math.cos(elapsed/90 + phase)))


class DemoNfsCollector:
    def __init__(self, scenario, reference_at):
        if scenario not in SCENARIOS:
            raise ValueError('Unknown NFS fixture scenario')
        self.scenario, self.reference_at = scenario, reference_at

    def sample(self, requested_at):
        result = []
        for index, mount in enumerate(MOUNTS):
            state, epoch = 'mounted', f'demo-{self.scenario}:mount-v1'
            elapsed = max(0, requested_at - REFERENCE)
            if self.scenario == 'counter_reset' and mount.mount_id == 'pi01-scratch' and requested_at >= self.reference_at - 300:
                epoch = 'demo-counter_reset:mount-v2'
                elapsed = requested_at - (self.reference_at - 300)
            slow = .22 if self.scenario == 'slow_server' else 1
            ops_rate = (120 + index * 35) * slow
            ops = cumulative(ops_rate, elapsed, index)
            retry_factor = .7 if self.scenario == 'retransmission_spike' and mount.worker_id == 'pi02' else .001
            retries = cumulative(ops_rate * retry_factor, elapsed, index)
            rtt_us = 250000 if self.scenario == 'slow_server' else 3500 + index * 2000
            counters = {
                'read_payload_bytes_total': cumulative((2+index) * 1024**2 * slow, elapsed, index),
                'write_payload_bytes_total': 0 if mount.access == 'ro' else cumulative(1.5 * 1024**2 * slow, elapsed, index),
                'rpc_operations_total': ops, 'rpc_transmissions_total': ops + retries,
                'rpc_rtt_microseconds_total': cumulative(ops_rate * rtt_us, elapsed, index+.2),
                'rpc_rtt_observations_total': ops,
            }
            if self.scenario == 'unavailable_mount' and mount.worker_id == 'pi03' and requested_at > self.reference_at-300:
                state, counters = 'unavailable', {name: None for name in COUNTER_UNITS}
            if self.scenario == 'missing_rpc' and mount.worker_id == 'pi02':
                counters = {key: None if key.startswith('rpc_') else value for key, value in counters.items()}
            result.append(NfsSample(mount, requested_at, epoch, state, counters))
        return tuple(result)

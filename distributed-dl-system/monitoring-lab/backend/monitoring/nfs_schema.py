"""Normalized client-mount counter contract; no collection or filesystem I/O."""
from dataclasses import dataclass
import math
from types import MappingProxyType
from typing import Mapping, Protocol, runtime_checkable

COUNTER_UNITS = {
    'read_payload_bytes_total': 'bytes', 'write_payload_bytes_total': 'bytes',
    'rpc_operations_total': 'operations', 'rpc_transmissions_total': 'transmissions',
    'rpc_rtt_microseconds_total': 'microseconds', 'rpc_rtt_observations_total': 'observations',
}
METRICS = {
    'nfs.read.payload_rate': ('bytes/second', 'NFS READ payload'),
    'nfs.write.payload_rate': ('bytes/second', 'NFS WRITE payload'),
    'nfs.rpc.operations_rate': ('operations/second', 'Completed logical RPC operations'),
    'nfs.rpc.rtt': ('seconds', 'Mean RPC round-trip time'),
    'nfs.rpc.retransmissions_rate': ('retransmissions/second', 'Extra RPC transmissions'),
    'nfs.rpc.retransmission_ratio': ('percent', 'Extra transmissions / all transmissions'),
}


@dataclass(frozen=True)
class NfsMount:
    mount_id: str
    worker_id: str
    server_id: str
    export: str
    mount_point: str
    namespace_id: str
    access: str = 'ro'
    filesystem: str = 'nfs4'

    def __post_init__(self):
        for name in ('mount_id', 'worker_id', 'server_id', 'export', 'mount_point', 'namespace_id'):
            value = getattr(self, name)
            if type(value) is not str or not 0 < len(value) <= 256 or '\0' in value:
                raise ValueError('Invalid NFS mount identity')
        if not self.export.startswith('/') or not self.mount_point.startswith('/') or self.access not in ('ro', 'rw') or self.filesystem not in ('nfs', 'nfs4'):
            raise ValueError('Invalid NFS mount metadata')


@dataclass(frozen=True)
class NfsSample:
    mount: NfsMount
    observed_at: float
    epoch: str
    state: str
    counters: Mapping[str, int | None]
    origin: str = 'simulated'
    source_id: str = 'demo-nfs-v1'
    role: str = 'client'

    def __post_init__(self):
        if type(self.observed_at) not in (int, float) or not math.isfinite(self.observed_at) or not 0 <= self.observed_at <= 253402300799:
            raise ValueError('Invalid NFS sample timestamp')
        if not isinstance(self.mount, NfsMount) or self.role != 'client' or self.state not in ('mounted', 'unavailable'):
            raise ValueError('Expected a client-mount observation')
        if self.origin not in ('actual', 'simulated') or type(self.epoch) is not str or not 0 < len(self.epoch) <= 128 or type(self.source_id) is not str or not 0 < len(self.source_id) <= 128:
            raise ValueError('NFS origin, source and counter epoch are required')
        if set(self.counters) != set(COUNTER_UNITS):
            raise ValueError('Expected every NFS counter, nullable when missing')
        if any(value is not None and (type(value) is not int or not 0 <= value < 2**64) for value in self.counters.values()):
            raise ValueError('NFS cumulative counters must be unsigned integers or null')
        object.__setattr__(self, 'counters', MappingProxyType(dict(self.counters)))

    def document(self):
        # Preserve exact unsigned counter values through JavaScript JSON parsing.
        from dataclasses import asdict
        return {'schema_version': 1, 'mount': asdict(self.mount), 'observed_at': self.observed_at,
                'counter_epoch': self.epoch, 'state': self.state, 'role': self.role,
                'origin': self.origin, 'source_id': self.source_id,
                'counters': {key: None if value is None else str(value) for key, value in self.counters.items()}}


@runtime_checkable
class NfsCollector(Protocol):
    """Future adapters return actual capture time, scope, nullable counters and epoch.

    requested_at is a replay clock for demo, NOT permission to backdate live reads.
    Phase8 LiveNfsCollector implements the explicit sidecar path; it never backdates
    actual captures. Consumers validate NfsSample; runtime reads are cache-only.
    """
    def sample(self, requested_at: float) -> tuple[NfsSample, ...]: ...

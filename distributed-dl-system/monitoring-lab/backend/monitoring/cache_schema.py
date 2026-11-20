"""Monitoring-only immutable cache registry contract. No legacy imports or I/O."""
from dataclasses import dataclass
import math
import re
from typing import Protocol, runtime_checkable

MAX_INTEGER = 2**53-1  # Exact JSON integers in the bounded demo contract.


def integer(value, nullable=False):
    if value is None and nullable:
        return
    if type(value) is not int or not 0 <= value <= MAX_INTEGER:
        raise ValueError('Expected a nonnegative safe integer')


def digest(value, nullable=False):
    if value is None and nullable:
        return
    if type(value) is not str or not re.fullmatch('[0-9a-f]{64}', value):
        raise ValueError('Expected a SHA-256 identity')


def timestamp(value, nullable=False):
    if value is None and nullable:
        return
    if type(value) not in (int, float) or not math.isfinite(value) or not 0 <= value <= 253402300799:
        raise ValueError('Invalid observation time')


def identifier(value):
    if type(value) is not str or not re.fullmatch('[A-Za-z0-9_-]{1,80}',value):
        raise ValueError('Invalid cache identifier')


@dataclass(frozen=True)
class CacheChunkSpec:
    offset: int
    length: int
    sha256: str

    def __post_init__(self):
        integer(self.offset);integer(self.length);digest(self.sha256)
        if not self.length or self.offset+self.length>MAX_INTEGER:
            raise ValueError('Invalid manifest chunk range')


@dataclass(frozen=True)
class CacheFile:
    path: str
    sha256: str | None
    size_bytes: int | None
    chunk_map: tuple[CacheChunkSpec,...] | None = None

    def __post_init__(self):
        if type(self.path) is not str or not 0 < len(self.path) <= 256 or self.path.startswith('/') or any(part in ('','..','.') for part in self.path.split('/')) or '\0' in self.path:
            raise ValueError('Expected a bounded logical file path')
        digest(self.sha256,True);integer(self.size_bytes,True)
        if self.chunk_map is not None and (type(self.chunk_map) is not tuple or len(self.chunk_map)>1000 or any(not isinstance(chunk,CacheChunkSpec) or self.size_bytes is None or chunk.offset+chunk.length>self.size_bytes for chunk in self.chunk_map)):
            raise ValueError('Invalid manifest chunk map')
        ranges={}
        for chunk in self.chunk_map or ():
            key=(chunk.offset,chunk.length)
            if key in ranges and ranges[key]!=chunk.sha256:raise ValueError('Conflicting digest for one manifest range')
            ranges[key]=chunk.sha256


@dataclass(frozen=True)
class CacheDataset:
    id: str
    name: str
    version: str
    manifest_sha256: str
    files: tuple[CacheFile,...]
    manifest_complete: bool = True

    def __post_init__(self):
        identifier(self.id);digest(self.manifest_sha256)
        if type(self.name) is not str or not 0<len(self.name)<=128 or type(self.version) is not str or not 0<len(self.version)<=32 or type(self.manifest_complete) is not bool:
            raise ValueError('Invalid dataset metadata')
        if type(self.files) is not tuple or len(self.files)>100 or any(not isinstance(file,CacheFile) for file in self.files) or len({file.path for file in self.files})!=len(self.files):
            raise ValueError('Invalid or duplicate dataset file list')
        sizes={}
        for file in self.files:
            if file.sha256 is not None:
                if file.sha256 in sizes and sizes[file.sha256]!=file.size_bytes:
                    raise ValueError('Conflicting sizes for one immutable object')
                sizes[file.sha256]=file.size_bytes
        if sum(file.size_bytes or 0 for file in self.files)>MAX_INTEGER:
            raise ValueError('Dataset byte bound exceeded')


@dataclass(frozen=True)
class CacheChunk:
    file_sha256: str
    sha256: str
    offset: int
    length: int
    verified_at: float | None

    def __post_init__(self):
        digest(self.file_sha256);digest(self.sha256);integer(self.offset);integer(self.length)
        timestamp(self.verified_at,True)
        if self.length==0 or self.offset+self.length>MAX_INTEGER:
            raise ValueError('Invalid chunk range')


@dataclass(frozen=True)
class CacheObject:
    sha256: str
    size_bytes: int
    state: str
    verified_at: float | None = None
    chunks: tuple[CacheChunk,...] = ()
    reported_bytes: int | None = None  # Informational only; never coverage evidence.

    def __post_init__(self):
        digest(self.sha256);integer(self.size_bytes);timestamp(self.verified_at,True);integer(self.reported_bytes,True)
        if self.state not in ('verified','partial','missing','corrupt','removed','unverified') or type(self.chunks) is not tuple or len(self.chunks)>1000 or any(not isinstance(chunk,CacheChunk) for chunk in self.chunks):
            raise ValueError('Invalid cache object observation')


@dataclass(frozen=True)
class WorkerCacheInventory:
    worker_id: str
    cache_id: str
    epoch: str
    sequence: int
    observed_at: float
    fresh_until: float
    full_snapshot: bool
    authenticated: bool
    objects: tuple[CacheObject,...]
    capacity_bytes: int | None
    disk_total_bytes: int | None
    disk_free_bytes: int | None
    lookup_hits: int | None = None
    lookup_misses: int | None = None

    def __post_init__(self):
        for value in (self.worker_id,self.cache_id,self.epoch):identifier(value)
        integer(self.sequence);timestamp(self.observed_at);timestamp(self.fresh_until)
        for value in (self.capacity_bytes,self.disk_total_bytes,self.disk_free_bytes,self.lookup_hits,self.lookup_misses):integer(value,True)
        if type(self.full_snapshot) is not bool or type(self.authenticated) is not bool or type(self.objects) is not tuple or len(self.objects)>4096 or any(not isinstance(obj,CacheObject) for obj in self.objects) or len({obj.sha256 for obj in self.objects})!=len(self.objects):
            raise ValueError('Invalid inventory')
        if self.fresh_until<=self.observed_at or self.disk_total_bytes is not None and self.disk_free_bytes is not None and self.disk_free_bytes>self.disk_total_bytes:
            raise ValueError('Invalid inventory interval or disk bounds')
        if sum(obj.size_bytes for obj in self.objects)>MAX_INTEGER:
            raise ValueError('Inventory byte bound exceeded')


@dataclass(frozen=True)
class CacheEviction:
    id: str
    worker_id: str
    object_sha256: str
    bytes_removed: int
    observed_at: float
    reason: str

    def __post_init__(self):
        identifier(self.id);identifier(self.worker_id);digest(self.object_sha256)
        integer(self.bytes_removed);timestamp(self.observed_at)
        if type(self.reason) is not str or not 0<len(self.reason)<=160:
            raise ValueError('Invalid eviction reason')


@dataclass(frozen=True)
class CacheRegistrySnapshot:
    datasets: tuple[CacheDataset,...]
    inventories: tuple[WorkerCacheInventory,...]
    evictions: tuple[CacheEviction,...]
    observed_at: float
    source_id: str = 'demo-cache-v1'
    origin: str = 'simulated'

    def __post_init__(self):
        timestamp(self.observed_at);identifier(self.source_id)
        if self.origin not in ('simulated','actual'):
            raise ValueError('Invalid cache provenance')
        for values,kind,limit,key in ((self.datasets,CacheDataset,50,'id'),(self.inventories,WorkerCacheInventory,3,'worker_id'),(self.evictions,CacheEviction,100,'id')):
            if type(values) is not tuple or len(values)>limit or any(not isinstance(item,kind) for item in values) or len({getattr(item,key) for item in values})!=len(values):
                raise ValueError('Invalid bounded registry snapshot')
        sizes={};chunks={}
        for dataset in self.datasets:
            for file in dataset.files:
                if file.sha256 is not None and file.size_bytes is not None:
                    if file.sha256 in sizes and sizes[file.sha256]!=file.size_bytes:raise ValueError('Conflicting cross-dataset object size')
                    sizes[file.sha256]=file.size_bytes
                for chunk in file.chunk_map or ():
                    key=(file.sha256,chunk.offset,chunk.length)
                    if key in chunks and chunks[key]!=chunk.sha256:raise ValueError('Conflicting chunk metadata across datasets')
                    chunks[key]=chunk.sha256


class CacheRegistryUnavailable(Exception):
    """Source unavailable; consumers must not manufacture empty/fresh inventory."""


@runtime_checkable
class CacheRegistryAdapter(Protocol):
    """Return a validated immutable observation; never repair/enroll/refresh a source.

    requested_at is the demo clock. Future live readers preserve genuine capture
    time and current trust/epoch/sequence, not the request timestamp.
    """
    def snapshot(self, requested_at: float) -> CacheRegistrySnapshot: ...

"""Monitoring-only training and decision contracts; no source I/O or legacy imports."""
from dataclasses import dataclass
import math
import re
from typing import Protocol,runtime_checkable

STATES=('RUNNING','QUEUED','COMPLETED','FAILED')
WORKERS=('pi01','pi02','pi03')
METRICS={'job.training.step':'steps','job.training.epoch':'epochs','job.loss':'dimensionless',
         'job.accuracy':'percent','job.training.samples_rate':'samples/second'}


def identifier(value):
    if type(value) is not str or not re.fullmatch('[A-Za-z0-9_-]{1,80}',value):raise ValueError('Invalid monitoring identity')


def number(value,*,integer=False,nullable=False):
    if value is None and nullable:return
    if type(value) not in ((int,) if integer else (int,float)) or not math.isfinite(value) or not 0<=value<=2**53-1:
        raise ValueError('Expected a finite nonnegative number')


@dataclass(frozen=True)
class TrainingPoint:
    observed_at: float
    global_step: int|None
    processed_samples: int|None
    loss: float|None
    accuracy_percent: float|None

    def __post_init__(self):
        number(self.observed_at)
        for value in (self.global_step,self.processed_samples):number(value,integer=True,nullable=True)
        number(self.loss,nullable=True);number(self.accuracy_percent,nullable=True)
        if self.accuracy_percent is not None and self.accuracy_percent>100:raise ValueError('Accuracy must be percent')


@dataclass(frozen=True)
class RankSeries:
    rank: int
    worker_id: str
    instrumented: bool
    points: tuple[TrainingPoint,...]

    def __post_init__(self):
        number(self.rank,integer=True)
        if self.worker_id not in WORKERS or type(self.instrumented) is not bool or type(self.points) is not tuple or len(self.points)>100 or any(not isinstance(point,TrainingPoint) for point in self.points):raise ValueError('Invalid rank telemetry')
        if any(a.observed_at>=b.observed_at for a,b in zip(self.points,self.points[1:])):raise ValueError('Training points must be ordered')
        if not self.instrumented and any(any(value is not None for value in (point.global_step,point.processed_samples,point.loss,point.accuracy_percent)) for point in self.points):raise ValueError('Uninstrumented rank cannot claim metrics')


@dataclass(frozen=True)
class JobAttempt:
    number: int
    world_size: int
    status: str
    started_at: float
    finished_at: float|None
    ranks: tuple[RankSeries,...]

    def __post_init__(self):
        number(self.number,integer=True);number(self.world_size,integer=True);number(self.started_at);number(self.finished_at,nullable=True)
        if not self.number or not 1<=self.world_size<=3 or self.status not in ('RUNNING','COMPLETED','FAILED') or type(self.ranks) is not tuple or any(not isinstance(rank,RankSeries) for rank in self.ranks):raise ValueError('Invalid attempt')
        if {rank.rank for rank in self.ranks}!=set(range(self.world_size)) or len(self.ranks)!=self.world_size or len({rank.worker_id for rank in self.ranks})!=self.world_size:raise ValueError('Incomplete or duplicate rank mapping')
        if self.finished_at is not None and self.finished_at<self.started_at:raise ValueError('Invalid attempt time interval')
        for rank in self.ranks:
            if any(point.observed_at<self.started_at or self.finished_at is not None and point.observed_at>self.finished_at for point in rank.points):raise ValueError('Point outside attempt interval')


@dataclass(frozen=True)
class JobCheckpoint:
    id: str
    attempt: int
    global_step: int
    state: str
    world_size: int
    acknowledged_ranks: tuple[int,...]
    size_bytes: int|None
    observed_at: float

    def __post_init__(self):
        identifier(self.id);number(self.attempt,integer=True);number(self.global_step,integer=True);number(self.size_bytes,integer=True,nullable=True);number(self.observed_at)
        if self.state not in ('candidate','committed') or type(self.world_size) is not int or not 1<=self.world_size<=3 or type(self.acknowledged_ranks) is not tuple or any(type(rank) is not int for rank in self.acknowledged_ranks) or len(set(self.acknowledged_ranks))!=len(self.acknowledged_ranks) or not set(self.acknowledged_ranks)<=set(range(self.world_size)):raise ValueError('Invalid checkpoint acknowledgments')
        if self.state=='committed' and set(self.acknowledged_ranks)!=set(range(self.world_size)):raise ValueError('Incomplete group cannot be committed')


@dataclass(frozen=True)
class RecoveryEvent:
    id: str
    attempt: int
    kind: str
    observed_at: float
    message: str
    checkpoint_id: str|None=None

    def __post_init__(self):
        identifier(self.id);number(self.attempt,integer=True);number(self.observed_at)
        if self.kind not in ('attempt_failed','failure_detected','replacement_selected','checkpoint_selected','checkpoint_copied','training_state_restored','training_resumed'):raise ValueError('Unknown recovery event')
        if type(self.message) is not str or not 0<len(self.message)<=300:raise ValueError('Invalid recovery message')
        if self.checkpoint_id is not None:identifier(self.checkpoint_id)


@dataclass(frozen=True)
class TrainingLog:
    id: str
    attempt: int
    rank: int
    worker_id: str
    observed_at: float
    level: str
    message: str

    def __post_init__(self):
        identifier(self.id);number(self.attempt,integer=True);number(self.rank,integer=True);number(self.observed_at)
        if self.worker_id not in WORKERS or self.level not in ('INFO','WARN','ERROR') or type(self.message) is not str or len(self.message)>1000:raise ValueError('Invalid bounded log')


@dataclass(frozen=True)
class JobRecord:
    id: str
    name: str
    owner: str
    status: str
    display_phase: str
    world_size: int
    target_steps: int
    target_epochs: int
    queued_at: float
    attempts: tuple[JobAttempt,...]
    checkpoints: tuple[JobCheckpoint,...]=()
    events: tuple[RecoveryEvent,...]=()
    logs: tuple[TrainingLog,...]=()

    def __post_init__(self):
        identifier(self.id);identifier(self.owner);number(self.queued_at)
        if self.status not in STATES or type(self.name) is not str or not 0<len(self.name)<=128 or type(self.display_phase) is not str or len(self.display_phase)>80 or type(self.world_size) is not int or not 1<=self.world_size<=3:raise ValueError('Invalid job metadata')
        number(self.target_steps,integer=True);number(self.target_epochs,integer=True)
        if not self.target_steps or not self.target_epochs or self.target_steps%self.target_epochs:raise ValueError('Expected explicit integral steps per epoch')
        for values,kind,limit in ((self.attempts,JobAttempt,5),(self.checkpoints,JobCheckpoint,50),(self.events,RecoveryEvent,100),(self.logs,TrainingLog,200)):
            if type(values) is not tuple or len(values)>limit or any(not isinstance(item,kind) for item in values):raise ValueError('Invalid bounded job records')
        attempts={item.number:item for item in self.attempts}
        if len(attempts)!=len(self.attempts) or [item.number for item in self.attempts]!=sorted(attempts):raise ValueError('Attempt identity must be unique/ordered')
        if self.attempts and self.attempts[-1].world_size!=self.world_size:raise ValueError('Job/current attempt world size differs')
        if self.status=='QUEUED' and self.attempts:raise ValueError('Queued fixture has no training attempt')
        for item in (*self.checkpoints,*self.events,*self.logs):
            if item.attempt not in attempts:raise ValueError('Record refers to unknown attempt')
        for checkpoint in self.checkpoints:
            if checkpoint.world_size!=attempts[checkpoint.attempt].world_size:raise ValueError('Checkpoint group mismatch')
        checkpoints={item.id:item for item in self.checkpoints}
        if len(checkpoints)!=len(self.checkpoints) or len({item.id for item in self.events})!=len(self.events) or len({item.id for item in self.logs})!=len(self.logs):raise ValueError('Duplicate observation identity')
        for event in self.events:
            if event.checkpoint_id is not None and (event.checkpoint_id not in checkpoints or checkpoints[event.checkpoint_id].state!='committed'):raise ValueError('Recovery source must be committed metadata')
        for log in self.logs:
            mapping={rank.rank:rank.worker_id for rank in attempts[log.attempt].ranks}
            if mapping.get(log.rank)!=log.worker_id:raise ValueError('Log rank/worker mapping mismatch')


@dataclass(frozen=True)
class SchedulerCandidate:
    worker_id: str
    eligible: bool|None
    available_cores: int|None
    available_memory_bytes: int|None
    cpu_percent: float|None
    cached_bytes: int|None
    required_bytes: int|None
    cache_evidence: str
    recorded_reasons: tuple[str,...]|None

    def __post_init__(self):
        if self.worker_id not in WORKERS or self.eligible is not None and type(self.eligible) is not bool:raise ValueError('Invalid scheduler candidate')
        for value in (self.available_cores,self.available_memory_bytes,self.cached_bytes,self.required_bytes):number(value,integer=True,nullable=True)
        number(self.cpu_percent,nullable=True)
        if self.cpu_percent is not None and self.cpu_percent>100 or self.cached_bytes is not None and self.required_bytes is not None and self.cached_bytes>self.required_bytes:raise ValueError('Invalid recorded resource/cache bounds')
        if self.cache_evidence not in ('verified_snapshot','unavailable') or self.cache_evidence=='unavailable' and self.cached_bytes is not None:raise ValueError('Cannot claim cache locality without evidence')
        reasons(self.recorded_reasons)


def reasons(values):
    if values is not None and (type(values) is not tuple or len(values)>10 or any(type(value) is not str or not 0<len(value)<=300 for value in values)):raise ValueError('Invalid recorded reasons')


@dataclass(frozen=True)
class SchedulerDecision:
    id: str
    job_id: str
    attempt: int|None
    observed_at: float
    requested_workers: int
    requested_cores_per_worker: int|None
    requested_memory_bytes_per_worker: int|None
    policy: str|None
    candidates: tuple[SchedulerCandidate,...]|None
    selected_workers: tuple[str,...]|None
    recorded_reasons: tuple[str,...]|None

    def __post_init__(self):
        identifier(self.id);identifier(self.job_id);number(self.attempt,integer=True,nullable=True);number(self.observed_at)
        for value in (self.requested_cores_per_worker,self.requested_memory_bytes_per_worker):number(value,integer=True,nullable=True)
        if type(self.requested_workers) is not int or not 1<=self.requested_workers<=3:raise ValueError('Invalid requested world size')
        if self.candidates is not None and (type(self.candidates) is not tuple or len(self.candidates)>3 or any(not isinstance(item,SchedulerCandidate) for item in self.candidates) or len({item.worker_id for item in self.candidates})!=len(self.candidates)):raise ValueError('Invalid candidate list')
        if self.selected_workers is not None:
            if type(self.selected_workers) is not tuple or len(self.selected_workers) not in (0,self.requested_workers) or len(set(self.selected_workers))!=len(self.selected_workers) or not set(self.selected_workers)<=set(WORKERS):raise ValueError('Invalid selected group')
            if self.candidates is not None and any(worker not in {item.worker_id for item in self.candidates if item.eligible is True} for worker in self.selected_workers):raise ValueError('Selected worker lacks recorded eligibility')
        if self.policy is not None and (type(self.policy) is not str or len(self.policy)>80):raise ValueError('Invalid policy')
        reasons(self.recorded_reasons)


class JobSourceUnavailable(Exception):pass
class SchedulerSourceUnavailable(Exception):pass

@runtime_checkable
class JobMonitoringAdapter(Protocol):
    """Return immutable bounded job observations. Never start/stop/repair real jobs."""
    def snapshot(self,requested_at:float)->tuple[JobRecord,...]: ...

@runtime_checkable
class SchedulerDecisionAdapter(Protocol):
    """Read recorded decisions only; absent reasons remain absent. Never rerun a selector."""
    def snapshot(self,requested_at:float)->tuple[SchedulerDecision,...]: ...

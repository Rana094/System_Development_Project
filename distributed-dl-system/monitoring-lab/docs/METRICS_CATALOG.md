# Proposed metrics catalog

Updated:2026-11-29 (Asia/Dhaka). **Phase8 supplies actual read-only node/NFS adapters. pi01 agent verified; Pi02/Pi03 and all Pi sidecar/NFS verification PENDING. Phase9 adds default-closed actual-record application snapshot adapters; real private verification NOT RUN. Earlier tables are historical; Phase8/9 sections are current.**
Names/units/intervals below are proposed. Availability refers to inspected existing
source capability, never proof of a current live measurement. Every row lists a
source/method, scope and proposed observation interval. All metrics can have
explicitly simulated demo equivalents; no demo value counts as existing availability.

## Source and availability keys

| Key | Source and future read method |
|---|---|
| H | `agent/agent.py` GET `/health`, bounded allowlisted HTTP |
| R | Same module GET `/resources`, safe field projection; no raw job/lease objects |
| J | `controller/job_store.py` tables, safe existing projections or consistent operator-supplied snapshot |
| Q | `controller/queue_policy.py`, owner_service and reservations from J; never invoke scheduler to measure it |
| E | Existing `recovery_events`, `staging_view.py`, `recovery_view.py`, approved records/snapshot |
| K | Committed checkpoint registry/transport JSON metadata, `checkpoint_protocol.py`, `checkpoint_schema.py`; bounded metadata only |
| T | Existing `results/system-timing.json` and approved `summary.json`; bounded JSON read, no report writer |
| C | Existing cache registry/admin projection (`cache_registry_schema.py`, `admin_storage_view.py`), approved records/snapshot |
| S | Existing staging acknowledgments/events/`staging_metrics.py`, approved records/snapshot |
| N | Existing `admin_observations.py` JSON and admin storage projection; no remote NFS probe |
| X | `transfer_metrics.py` process-local verified-copy snapshots; only usable if already exported by active runtime |
| P | Existing `power_*` records/authorized read projection; no wake, manager construction or MQTT |
| O | Monitoring's own future coordinator/storage measurements |
| L | Workload-specific existing training log/summary schema; parser must be approved, bounded and owner-filtered |

Availability: **S** = implemented existing resource/health source; live not queried.
**C** = conditional existing records/instrumentation, deployment/schema/export/access
not verified. **D** = derivable if required real observations exist. **U** = no
verified read source today, including monitoring instrumentation not yet built.

Scopes: `node`, `cluster`, `job`, `attempt`, `rank`, `node/dataset`, `source`, `monitor`.
An attempt/rank is always bound to job + retry/attempt identity, not rank number alone.
Student visibility is limited to own job/attempt/rank data and approved aggregate
node capacity; detailed cluster/cache/NFS/power/source metrics require admin.

## Resources and worker availability

| Metric name | Unit | Source / collection method | Scope | Sample interval | Available today |
|---|---|---|---|---|---|
| `node.agent.reachable` | boolean | H success/failed poll; derived reachability only | node | 5 s | D |
| `node.agent.last_success_age` | seconds | H retained last success and local clock | node | 5 s | D |
| `node.state` | enum | R `node_state` | node | 5 s | S |
| `node.cpu.utilization` | percent | R `cpu.usage_percent` | node | 5 s | S |
| `node.cpu.logical_cores` | cores | R `cpu.logical_cores` | node | 5 s | S |
| `node.cpu.physical_cores` | cores | R `cpu.physical_cores`, nullable | node | 5 s | S |
| `node.cpu.available_cores` | cores | R `cpu.available_cores` (slot semantics) | node | 5 s | S |
| `node.cpu.frequency` | MHz | R `cpu.frequency_mhz`, nullable | node | 5 s | S |
| `node.memory.total` | bytes | R `memory.total_gb` × 1024^3, approximate | node | 5 s | D |
| `node.memory.available` | bytes | R `memory.available_gb` × 1024^3, approximate | node | 5 s | D |
| `node.memory.used` | bytes | R `memory.used_gb` × 1024^3, approximate | node | 5 s | D |
| `node.memory.utilization` | percent | R `memory.usage_percent` | node | 5 s | S |
| `node.disk.root.total` | bytes | R `disk.total_gb` × 1024^3, approximate | node | 5 s | D |
| `node.disk.root.free` | bytes | R `disk.free_gb` × 1024^3, approximate | node | 5 s | D |
| `node.disk.root.utilization` | percent | R `disk.usage_percent` | node | 5 s | S |
| `node.network.tx_rate` | bits/second | R `network.upload_mbps` × 1,000,000 | node | 5 s | D |
| `node.network.rx_rate` | bits/second | R `network.download_mbps` × 1,000,000 | node | 5 s | D |
| `node.temperature` | Celsius | R `temperature_c`, nullable thermal sensor | node | 5 s | S |
| `node.slots.total` | slots | R `slots.total` | node | 5 s | S |
| `node.slots.available` | slots | R `slots.available` | node | 5 s | S |
| `node.gpu.total` | devices | R `gpu.total` | node | 5 s | S |
| `node.gpu.available` | devices | R `gpu.available` | node | 5 s | S |
| `cluster.nodes.reachable` | nodes | Aggregate H successes within freshness window | cluster | 5 s | D |
| `cluster.slots.available` | slots | Sum fresh R slots with coverage count | cluster | 5 s | D |
| `node.power.state` | enum | No verified physical power sensor | node | unavailable | U |
| `node.power.consumption` | watts | No verified consumption meter | node | unavailable | U |
| `node.cpu.throttled` | boolean | No inspected worker field | node | unavailable | U |
| `node.uptime` | seconds | No inspected worker resource field | node | unavailable | U |

Resource unit conversion does not recover precision lost by rounding to 0.01 GiB.
Network measurements are NIC-wide and caller-window dependent, not per-job/NFS
throughput. First/missing-interface zeros are ambiguous; flag unknown baseline
rather than promising zero traffic. Unreachable never establishes physical power state.
Cluster totals include measured/configured coverage and never treat absent nodes as zero.

## Jobs, scheduler and training

| Metric name | Unit | Source / collection method | Scope | Sample interval | Available today |
|---|---|---|---|---|---|
| `job.state` | enum | J persisted status | job | 10 s | C |
| `job.display_phase` | enum | E staging/recovery projection, separate from status | job | 10 s | C |
| `queue.jobs` | jobs | J counts by status after authorization | cluster/owner | 10 s | D |
| `queue.wait_seconds` | seconds | J queued_at to scheduled_at; pending age separate flag | job | 10 s | D |
| `queue.position_recorded` | position | Existing approved overview projection only | job | 10 s | C |
| `scheduler.reserved_slots` | slots | Q count recorded reservations | cluster | 10 s | D |
| `scheduler.selection_duration` | seconds | Existing `scheduler_metrics.py` duration_ns / 1e9; no universal export | cluster | read existing export every 10 s | C |
| `scheduler.eligible_nodes` | nodes | Existing recorded SelectionDecision only | cluster | read existing export every 10 s | C |
| `job.retry_count` | retries | J retry_count | job | 10 s | C |
| `job.attempts` | attempts | J attempt records count (not retry_count alone) | job | 10 s | D |
| `job.rank.state` | enum | J job_ranks with attempt binding | rank | 10 s | C |
| `job.wall_elapsed` | seconds | J first start to now/finish with clock quality | job | 10 s | D |
| `job.submission_to_completion` | seconds | T submission_to_completion_seconds | job | 10 s on new terminal record | C |
| `job.training_wall` | seconds | T full_training_wall_seconds | job | 10 s on new terminal record | C |
| `job.training_loop` | seconds | T final_attempt_training_loop_seconds | job | 10 s on new terminal record | C |
| `job.training_program` | seconds | T final_attempt_training_program_seconds | job | 10 s on new terminal record | C |
| `job.rank.training_loop` | seconds | T final_attempt_rank_timings | rank | 10 s on new terminal record | C |
| `job.loss` | dimensionless | L supported log/summary metric; never load .pt | job/rank | 10 s if schema supported | C |
| `job.accuracy` | percent | L supported log/summary, explicit fraction-to-percent mapping | job/rank | 10 s if schema supported | C |
| `job.training.epoch` | epochs | L supported structured progress, not guaranteed | job/rank | 10 s if schema supported | C |
| `job.training.samples_rate` | samples/second | No universal structured samples/time source verified | job/rank | unavailable | U |

Queue position is a transient projection, not resource eligibility or a promise of
dispatch order. Never call fair_order/select_best_node against original state to
manufacture a measured scheduler decision. Trainer loop/program durations apply
only to final instrumented attempt; DDP job totals use max rank time, not sum.
Loss/accuracy/epochs are not guaranteed for arbitrary submissions. Built-in logs
print accuracy percentages; other workloads may use fractions, MSE or other metrics.

## Checkpoint and recovery

| Metric name | Unit | Source / collection method | Scope | Sample interval | Available today |
|---|---|---|---|---|---|
| `checkpoint.committed_step` | steps | K committed JSON metadata global_step | job | 10 s | C |
| `checkpoint.size` | bytes | K existing committed size metadata | job | 10 s | C |
| `checkpoint.age` | seconds | K source created/commit time and now; label selected basis | job | 10 s | D |
| `checkpoint.completed` | boolean | K completed flag in committed metadata | job | 10 s | C |
| `checkpoint.rank_acknowledged` | ranks | K complete group acknowledgments only | job/attempt | 10 s | C |
| `recovery.inputs_ready` | ranks | E inputs_ready_ranks | job/attempt | 10 s | C |
| `recovery.checkpoints_ready` | ranks | E checkpoint_ready_ranks, nullable/not-required | job/attempt | 10 s | C |
| `recovery.restored` | ranks | E restored_ranks/training-state acknowledgments | job/attempt | 10 s | C |
| `recovery.failure_detection` | seconds | E failure injection to detection; both required | attempt | 10 s after event | D |
| `recovery.restart_delay` | seconds | E detection to replacement start, exact event pair | attempt | 10 s after event | D |
| `recovery.resume_latency` | seconds | E detection to confirmed training-state restore | attempt | 10 s after event | D |
| `recovery.total_interruption` | seconds | E explicit fault to confirmed resume | attempt | 10 s after event | D |

Controller observation of a failed attempt's end is not exact physical failure
time. No synthetic failure injection is authorized. Missing/out-of-order/skewed
event pairs produce null with quality flags; copied checkpoint != confirmed restore.
Do not expose checkpoint/lease tokens, local paths, state tensors or archive bytes.

## Cache, storage and NFS

| Metric name | Unit | Source / collection method | Scope | Sample interval | Available today |
|---|---|---|---|---|---|
| `cache.inventory.state` | enum | C reported_fresh/stale_or_untrusted/not_reported | node | 10 s | C |
| `cache.inventory.age` | seconds | C inventory_updated_at_ns/time | node | 10 s | C |
| `cache.verified_bytes` | bytes | C VERIFIED entries from fresh authenticated session | node | 10 s | C |
| `cache.disk.total` | bytes | C disk_total_bytes | node | 10 s | C |
| `cache.disk.free` | bytes | C disk_free_bytes | node | 10 s | C |
| `cache.disk.available` | bytes | C disk_available_bytes (distinct from free) | node | 10 s | C |
| `cache.limit` | bytes | C currently nullable admin field, no verified populated source | node | unavailable until source exists | U |
| `cache.dataset.required` | bytes | C current-head unique artifact sizes | node/dataset | 10 s | D |
| `cache.dataset.cached` | bytes | C fresh verified artifact overlap | node/dataset | 10 s | D |
| `cache.dataset.coverage` | percent | C cached/required ×100; zero-byte completeness handled separately | node/dataset | 10 s | D |
| `cache.dataset.complete` | boolean | C all required files verified, including zero-byte files | node/dataset | 10 s | D |
| `staging.cache_hit_bytes` | bytes | S acknowledged request metrics cache_hit_bytes | rank/attempt | 10 s on new acknowledgment | C |
| `staging.staged_bytes` | bytes | S acknowledged request metrics staged_bytes | rank/attempt | 10 s on new acknowledgment | C |
| `staging.workspace_copy_bytes` | bytes | S acknowledged request metrics workspace_copy_bytes | rank/attempt | 10 s on new acknowledgment | C |
| `staging.verification_time` | seconds | S verification_ns /1e9 | rank/attempt | 10 s on new acknowledgment | C |
| `staging.copy_time` | seconds | S copy_ns /1e9 | rank/attempt | 10 s on new acknowledgment | C |
| `staging.cache_reuse_ratio` | percent | S hit/(hit+staged) ×100 in same request; zero denominator null | rank/attempt | 10 s on new acknowledgment | D |
| `cache.copy.failures` | failures | `metrics.py` process-local copy_failures if already exported | node/cache handle | read existing export every 10 s | C |
| `cache.corruptions` | events | `metrics.py` process-local cache_corruptions if already exported | node/cache handle | read existing export every 10 s | C |
| `nfs.mount.state` | enum | N source mount identity observation | node | 10 s | C |
| `nfs.mount.observation_age` | seconds | N observed_at_ns/time | node | 10 s | D |
| `nfs.io.state` | enum | N currently untested/unknown unless an existing observation proves otherwise | node | 10 s record read only | C |
| `nfs.copy.payload_rate` | bytes/second | X median_bytes_per_second of verified copies | node | read existing export every 10 s | C |
| `nfs.copy.sample_count` | samples | X recent retained successful copy samples | node | read existing export every 10 s | C |
| `nfs.wire_bandwidth` | bits/second | No protocol-specific wire counter source verified | node/cluster | unavailable | U |
| `nfs.rpc_latency` | seconds | No verified existing RPC latency exporter | node | unavailable | U |

Catalog fields may require narrower per-dataset records than current admin aggregate
coverage exposes; if safe bindings are absent, remain unavailable. Admin projection
currently bounds current dataset heads to 20, history to 10/worker and scan to 300
events: carry coverage/truncation fields, never present them as exhaustive history.
Freshness is bounded by persisted TTL, session/epoch/auth/sequence and heartbeat,
not just collection time. Mount observation leaves `io_status:untested` in current
admin projection. Do not trigger automount, reads or benchmark copies for a metric.
Copy and verification durations overlap; staged bytes are logical payload, not
wire bytes; rank totals sum copies and may repeat the same dataset. Process-local
counters reset with process/cache handles and are not globally persistent totals.

## ESP32 and monitoring health

| Metric name | Unit | Source / collection method | Scope | Sample interval | Available today |
|---|---|---|---|---|---|
| `power.device.connection` | enum | P existing heartbeat/connection observation | node | 10 s | C |
| `power.device.heartbeat_age` | seconds | P trusted recorded heartbeat time and original TTL | node | 10 s | D |
| `power.request.state` | enum | P stored request state, with original mock/mqtt origin | node/request | 10 s on new record | C |
| `power.pulse.reported_duration` | milliseconds | P configured/requested duration; label reported, not measured contacts | node/request | 10 s on new record | C |
| `power.worker.last_health_age` | seconds | P last actual successful worker health observation | node | 10 s | D |
| `power.recovery.confirmed` | boolean | P actual healthy reconnect evidence; simulated reconnect separately labeled | node/request | 10 s on new record | C |
| `monitor.collection.duration` | seconds | O monotonic poll duration | source | each poll | U |
| `monitor.collection.errors` | errors | O counter with monitor process reset ID | source | each poll | U |
| `monitor.source.last_success_age` | seconds | O last successful accepted read | source | 5 s | U |
| `monitor.source.state` | enum | O enabled/disabled/healthy/degraded/error | source | 5 s | U |
| `monitor.storage.size` | bytes | O monitoring DB/storage files only | monitor | 60 s | U |

Power source mock mode simulates device state/receipts, and can still contain actual
worker health probes; provenance is per signal. Current software does not measure
relay contacts, Pi wattage or shutdown state. Source record reads may be historical;
do not construct the original manager (it initializes/reconciles DB state).

## Common collection/quality rules

Intervals describe future polling of existing observations, not how often original
training/cache events occur. Terminal metrics are read on changed records and deduplicated.
No source is live-verified in Phase 0. API payload fields and freshness thresholds
are specified in API_CONTRACT. Historical imports retain original capture time;
unavailable values are null. Never conflate zero, not-required, unknown, untested,
stale and disabled. Additional metrics require a catalog row and a source/ownership
review before implementation.

## Phase 2 implemented demo coverage — 2026-11-18

All demo observations have origin=simulated and source_id=demo-v1. None establishes
an existing live source or hardware capability. Implemented node metric names:
cpu.utilization; memory.total/used/available/utilization; disk.root.total/free/
utilization; network.rx_rate/tx_rate; temperature, all prefixed node. Units and
live availability remain as cataloged above. Synthetic node/reporting/job counts,
job rows and recent events are dashboard projections, not live job-store reads.

| New metric name | Unit | Source/method | Scope | Demo interval | Live availability today |
|---|---|---|---|---|---|
| cluster.cpu.utilization | percent | demo-v1 deterministic fresh-node projection | cluster | 5s snapshot; optional 15s UI refresh | D, future approved fresh CPU aggregation |
| cluster.memory.utilization | percent | demo-v1 fresh RAM projection | cluster | 5s snapshot; optional 15s UI refresh | D, future weighted fresh RAM aggregation |
| cluster.network.rx_rate | bits/second | demo-v1 fresh NIC receive projection | cluster | 5s snapshot; optional 15s UI refresh | D, future fresh NIC sum with coverage |
| cluster.network.tx_rate | bits/second | demo-v1 fresh NIC transmit projection | cluster | 5s snapshot; optional 15s UI refresh | D, future fresh NIC sum with coverage |

The current replay covers exactly fresh pi01 (1/3 configured workers), so these
cluster values equal its data; stale pi02/offline pi03 are excluded, never zeroed.
Future multi-node aggregation must specify weights/sums before live use.
History is generated at requested sample spacing and anchored to its end; windows
15m/1h/6h/24h use 15/30/120/300-second steps. No persistent sample retention exists.
Offline current values and missing thermal readings are null; stale latest values
retain observed times. History gap slots have sample_at but null observed_at/value.
Old historical values retain age/stale flags without becoming current readings.

Processes (PID/name/CPU/RAM), filesystem/mount rows and log entries are explicit
admin-only demo fixtures. They have no verified original process/log collector,
are not newly invented existing APIs, and carry demo_only=true. NFS fixture shows
mounted metadata separately from io_status=untested; no I/O probe or mount occurs.
Node Jobs shows only the selected demo owner's rows unless demo-admin is chosen.

## Phase 3 NFS client-mount metrics — 2026-11-19

Implemented source **demo-nfs-v1**, adapter demo_nfs, origin=simulated. Admin-only.
These metrics are available in the standalone demo today; **no verified live
per-mount payload/RPC exporter exists in the inspected project**. A collector
protocol is defined, with no live implementation, parser, registration or probe.
The older proposed nfs.rpc_latency and nfs.wire_bandwidth rows remain unimplemented;
they are not aliases for the following payload/RTT metrics. No NIC-derived NFS series.

| Metric name | Unit | Source / collection method | Scope | Sampling interval | Available today |
|---|---|---|---|---|---|
| nfs.read.payload_rate | bytes/second (UI MiB/s) | Demo cumulative NFS READ payload delta / elapsed seconds | client mount; covered selection/worker sum | API5s default; UI15/30/120/300s windows | Demo yes; live U |
| nfs.write.payload_rate | bytes/second (UI MiB/s) | Demo cumulative NFS WRITE payload delta / elapsed seconds | client mount; covered selection/worker sum | Same | Demo yes; live U |
| nfs.rpc.operations_rate | operations/second | Demo completed RPC counter delta / elapsed seconds | client mount; covered selection/worker sum | Same | Demo yes; live U |
| nfs.rpc.rtt | seconds (UI ms) | Delta cumulative RTT microseconds / delta observation count /1e6 | client mount; observation-weighted selection/worker mean | Same | Demo yes; live U |
| nfs.rpc.retransmissions_rate | retransmissions/second | (Delta all transmissions - delta completed RPC operations) / elapsed | client mount; covered selection/worker sum | Same | Demo yes; live U |
| nfs.rpc.retransmission_ratio | percent | 100*extra transmissions / all transmissions in same completed cohort | client mount; transmission-weighted selection ratio | Same | Demo yes; live U |

Raw schema counters are part of each mount observation, not generic /metrics routes:

| Counter key | Unit | Source / collection method | Scope | Sampling interval | Available today |
|---|---|---|---|---|---|
| read_payload_bytes_total | bytes | Demo cumulative READ payload fixture | client mount + namespace + source + epoch | On request; paired at selected step | Demo yes; live U |
| write_payload_bytes_total | bytes | Demo cumulative WRITE payload fixture | Same | Same | Demo yes; live U |
| rpc_operations_total | operations | Demo cumulative completed logical RPC fixture | Same | Same | Demo yes; live U |
| rpc_transmissions_total | transmissions | Demo cumulative attempts for completed RPC cohort | Same | Same | Demo yes; live U |
| rpc_rtt_microseconds_total | microseconds | Demo cumulative RTT sum | Same | Same | Demo yes; live U |
| rpc_rtt_observations_total | observations | Demo matching cumulative RTT denominator | Same | Same | Demo yes; live U |

All counters are nullable unsigned64 integers, encoded as decimal strings in JSON.
No frontend subtraction or random values. The backend pairs capture timestamps and
uses actual elapsed seconds. Units are canonical in the API and converted only for
display. Changes of identity/epoch, resets, decreases, missing baselines/counters,
invalid timestamps, oversized gaps and unavailable mounts produce gaps/quality flags.
Zero bytes/operations can be measured; zero RTT observations or transmissions makes
the corresponding mean/fraction null. Missing values never mean zero traffic.

Client selection and worker comparison sum valid aligned rates only. RTT uses
sum duration/sum observations; retry fraction uses sum extras/sum transmissions.
Covered/selected mount counts accompany every derived metric; all-missing is null.
A single mount reset may leave a partial aggregate, while that mount has a gap.

| Projection field (not a scalar metric name) | Unit | Source / method | Scope | Interval | Available today |
|---|---|---|---|---|---|
| mount.state / mount.health | enum | Demo mounted/unavailable observation and client RTT/retry/missing rules | client mount | Snapshot request | Demo yes; original mount metadata conditional N; live health U |
| summary.health | enum | Selected client health projection; no server probe | selected client mounts | Snapshot request | Demo yes; live U |
| summary.configured_mounts / selected_mounts / mounted / unavailable | mounts | Demo catalog/filter/state counts | selection | Snapshot request | Demo yes; live U |
| summary.missing_rpc_mounts | mounts | Selected mounts with missing raw RPC counters | selection | Snapshot request | Demo yes; live U |
| server.status | enum not_measured | Topology metadata only; no counters | server | Snapshot request | Metadata demo yes; live server metrics U |

Fixtures: healthy (3 readonly input mounts +1 writable scratch); slow_server
(250ms-class client RTT/reduced payload); retransmission_spike (pi02 high extras);
unavailable_mount (pi03 final300s gap); missing_rpc (pi02 RPC null, payload remains);
counter_reset (scratch epoch changes300s before history end). Scenarios are an
independent NFS replay, not a reconciliation with Phase 2 worker resource health.
All mounts, exports and namespaces here are synthetic. No write to any export occurs.

Payload semantics and future adapter research references:
[Linux per-mount NFS iostat counters](https://raw.githubusercontent.com/torvalds/linux/master/include/linux/nfs_iostat.h),
[Linux completed RPC accounting](https://raw.githubusercontent.com/torvalds/linux/master/net/sunrpc/stats.c),
[nfs-utils mountstats calculations](https://raw.githubusercontent.com/linux-nfs/nfs-utils/master/tools/mountstats/mountstats.py).
The kernel distinguishes server READ/WRITE payload from application syscall bytes.
RPC attempts and operations must share a completion cohort. This application's
retry fraction divides by all transmissions; nfs-utils divides retransmissions by
operations. Version-specific parsing and deployment support are **unverified**.

## Phase 4 implemented Cache Explorer projections — 2026-11-19

All new values are demo-only, admin-only projections under /admin/cache and dataset
detail; they are **not** additions to generic /metrics/latest or /metrics/history.
Application source=demo-cache-v1; FS-Cache source=demo-fscache-v1; origin=simulated.
Collection is a pure backend fixture snapshot on request, bucketed5s; refresh is manual.
No live cache adapter, FS-Cache parser or source read exists. MB display is decimal1e6.

| Projection field | Unit | Source / collection method | Scope | Interval | Available today |
|---|---|---|---|---|---|
| dataset.required_bytes | bytes | Immutable manifest unique digest/size sum | dataset version | Snapshot request | Demo; existing whole-file metadata conditional C |
| worker.cached_bytes / local_bytes | bytes | Fresh trusted whole-file proof or verified manifest chunk interval union | dataset version / worker | Same | Demo file/chunk; live file D, chunk U |
| worker.proven_lower_bound_bytes | bytes | Sum independent proven intervals when total metadata is incomplete | dataset / worker | Same | Demo; live D only with approved evidence |
| worker.coverage_percent | percent |100*cached/known positive required bytes | dataset / worker | Same | Demo; live D |
| worker.complete / coverage_state | bool|null / enum | All required unique objects proven, including zero-byte identity | dataset / worker | Same | Demo; whole-file live D, chunk U |
| dataset.cached_workers / partial_workers / unknown_workers | worker IDs | Proven completeness/coverage projection | dataset version | Same | Demo; live D |
| dataset.logical_file_paths / unique_objects / worker.complete_objects | objects/paths | Manifest paths vs deduplicated content and proof counts | dataset / worker | Same | Demo; live C/D |
| worker.remote_required_bytes | bytes | Known required minus verified local for one full staging pass | dataset / worker | Same | Demo estimate; live D |
| worker.transfer_savings_estimate_bytes | bytes | Reusable application bytes assuming one full pass; no network measurement | dataset / worker | Same | Demo estimate; live D with same assumption |
| worker.files[].verified_ranges | byte offset intervals | Report parent/chunk digest/range/time matched to authoritative manifest | immutable object / worker | Same | Demo; live U |
| application.workers[].logical_verified_bytes | bytes | Unique inventory content/range union across datasets | worker / application cache epoch | Same | Demo; existing verified whole-file bytes C |
| application.workers[].capacity_bytes | bytes | Explicit configured synthetic application cache capacity | worker / application cache | Same | Demo; original populated limit unverified U |
| application.workers[].utilization_percent | percent |100*known logical bytes/positive application capacity | worker / application cache | Same | Demo; live D if capacity exists |
| application.workers[].physical_allocated_bytes | bytes | No physical allocation source | worker / application cache | Unavailable | Null; live U |
| application.workers[].disk_total_bytes / disk_used_bytes | bytes | Separate worker filesystem fixture; used=total-free | worker filesystem | Snapshot request | Demo; live source C/S, not app usage |
| application.workers[].lookup_hits / lookup_misses | requests | Compatible synthetic application lookup counters since cache epoch | worker / application cache | Same | Demo pi01/pi03; pi02 null; live U |
| application.workers[].hit_ratio_percent | percent |100*hits/(hits+misses), known compatible nonzero denominator | worker / application cache | Same | Demo where counters exist; live U |
| application.workers[].inventory_status | enum | Observation/trust/full snapshot/epoch/sequence/fresh-until validation | worker / cache identity | Same | Demo; existing inventory C |
| application.evictions[].bytes_removed | bytes | Explicit synthetic eviction event logical object bytes | event / worker / object | Fixture event, read on snapshot | Demo; existing removal alone insufficient C/U |
| application.evictions[].observed_at / reason | UTC time / text | Explicit bounded eviction event metadata | event | Same | Demo; actual cause export unverified U |
| fscache.workers[].read_operations_total | operations | Independent synthetic FS-Cache read count, epoch-bound | worker-wide kernel cache | Snapshot request | Demo pi01; live U |
| fscache.workers[].write_operations_total | operations | Independent synthetic FS-Cache write count | worker-wide kernel cache | Same | Demo pi01; live U |
| fscache.workers[].objects_culled_total | objects | Synthetic kernel cache culls; not app evictions | worker-wide kernel cache | Same | Demo pi01; live U |
| fscache.workers[].backing_used_bytes | bytes | Separate synthetic backing-cache usage | kernel backing cache / worker | Same | Demo pi01; live U |
| fscache.workers[].lookup_hits / lookup_misses / hit_ratio_percent | requests / percent | No compatible lookup denominator in this profile | kernel cache / worker | Unavailable | Null, including available pi01; live U |
| fscache.workers[].status | enum | Synthetic available/disabled/statistics_unavailable fixture | kernel cache / worker | Snapshot request | Demo; real enablement/version unverified U |
| cross_layer_total_bytes / cross_layer_savings_bytes | bytes | Deliberately no cross-layer addition | cross layer | Unavailable | Always null |

Whole-file records require exact digest/size/verification; byte progress never proves
partial caching. Chunks require trusted manifest mapping plus matching verified parent/
chunk/range/time. Union overlaps; whole-file proof dominates chunks; aliases/shared
datasets count once in worker usage. Missing/untrusted/stale evidence is unknown,
not zero. Valid lower bounds do not become percentage estimates. Zero-byte file
completeness is separate from a byte ratio. Physical allocation is not measured.

FS-Cache read/write counts are I/O operations, not a hit/miss pair; disabled or absent
stats do not become zero. Kernel stats depend on configuration/version. Source reference:
[Linux FS-Cache statistics](https://docs.kernel.org/filesystems/caching/fscache.html).
This reference supplies semantics only; no installed support is verified.

The three layer labels are Application cache, Linux FS-Cache, NFS storage. Do not
sum their bytes, counts, utilization or savings; backing bytes may describe overlapping
payload representations and worker disk usage contains unrelated data. Per-dataset
one-reuse savings are advisory logical demand, not physical network reduction, and
must not be summed across shared/overlapping dataset versions.

## Phase 5 implemented training and scheduler coverage — 2026-11-19

Source demo-jobs-v1 (adapter demo_jobs); decisions demo-scheduler-v1. All values
simulated; no verified universal live training/decision exporter. APIs are owner-scoped
/jobs/* and admin /admin/scheduler/decisions*, not generic metrics endpoints.

| Metric or projection | Unit | Source / method | Scope | Interval | Available today |
|---|---|---|---|---|---|
| job.training.step | steps | Structured demo point global_step | job/attempt/coordinator or rank |17 observations per attempt; manual refresh | Demo; live workload-specific C |
| job.training.epoch | completed epochs | Explicit step / steps-per-epoch floor | Same | Same | Demo; live D only with declared epoch semantics |
| job.loss | dimensionless | Synthetic training-loss observation | Same; DDP coordinator is not a reduction | Same | Demo; original workload logs conditional C |
| job.accuracy | percent | Synthetic validation-accuracy observation | Same | Same | Demo; original workload logs conditional C |
| job.training.samples_rate | samples/second | Processed-sample counter delta / actual elapsed | rank or all aligned ranks | Paired sample windows <=300s | Demo single/ranks0,1; group DDP null; live U |
| processed_samples (internal counter) | processed samples | Structured demo cumulative attempt/rank counter | rank/attempt | Each training point | Demo; no universal live source U |
| progress_percent | percent |100*recorded global step/explicit target | latest job/attempt | Snapshot5s buckets; manual refresh | Demo; live D with supported progress metadata |
| completed_epochs / target_steps / target_epochs | epochs / steps | Explicit fixture workload metadata | job | Snapshot request | Demo; live workload-specific C |
| world_size / rank-worker mapping | ranks / identity | Explicit attempt/rank records | job/attempt | Snapshot request | Demo single and3-rank; existing job_ranks C |
| ddp.all_reduce_duration / ddp.barrier_wait | seconds | No synchronization instrumentation | job/attempt/rank | Unavailable | Null; live U |
| ddp.gradient_sync_bytes | bytes | No synchronization instrumentation | Same | Unavailable | Null; live U |
| ddp.rank_skew | seconds | No validated alignment/skew instrumentation | Same | Unavailable | Null; live U |
| checkpoint global_step / size_bytes / state / acknowledgments | steps / bytes / enum / ranks | Bounded synthetic metadata; no payload access | job/attempt/checkpoint | Recorded event; read on refresh | Demo; original metadata conditional C |
| recovery detection_to_restore_seconds | seconds | Ordered detection and explicit restoration events | job/recovery attempt | Recorded event pairs | Demo80s; live D if both exist |
| recovery resume_latency_seconds | seconds | Ordered detection, restoration and resume events | Same | Same | Demo100s; live D |
| recovery fault_to_detection_seconds | seconds | No physical fault timestamp in fixture | Same | Unavailable | Null; live D only with actual fault/detection pair |
| scheduler candidate resources | cores / bytes / percent | Recorded demo trace; no live recomputation | decision/worker | Recorded decision snapshot | Demo; optional existing trace C |
| scheduler candidate eligibility / selected workers / reasons | bool|null / IDs / text | Recorded trace fields only | decision | Same | Demo recorded/absent examples; actual history unverified C/U |
| scheduler application cached/required bytes | bytes | Verified metadata captured with the decision | decision/worker/application layer | Same | Demo; real approved evidence C/D |
| scheduler remote_bytes_estimate | bytes | Known recorded required-cached | decision/worker | Same | Demo logical estimate; live D if evidence exists |
| scheduler selected_remote_bytes_estimate | bytes | Sum known estimates for complete recorded selected group | decision/selected group | Same | Demo504MB DDP; no wire measurement |
| training logs | timestamped bounded text | Synthetic structured lines, no filesystem | owner/job/attempt/rank | On request; tail max200 | Demo; real sanitized source conditional C |

Attempt boundaries are reset identities. Throughput needs actual positive elapsed time,
nondecreasing counters and complete aligned rank coverage for a group. First/missing/
reset/oversized-gap samples are null; valid zero traffic is zero. Loss/accuracy/step
DDP job metrics are coordinator observations; no global weighted mean is fabricated.
Sync metrics are unavailable regardless of rank performance. Epoch means completed
count for this explicit workload; a future parser cannot assume arbitrary trainer semantics.

Checkpoint copy != committed group != restored model/optimizer. An incomplete2/3 DDP
candidate remains candidate; missing physical-fault time leaves detection latency unknown.
Scheduler missing reasons/candidates/constraints stay absent. Estimates repeat one full
application dataset copy per selected worker and cannot be added to FS-Cache/NFS traffic.
Demo incidents and training windows are relative to snapshot time, not persisted records.

## Phase7 experiment and report measurements — 2026-11-20

No live source has been added. These names are monitoring experiment fields rather
than promises that the original system exports them. Sampling is one record per run;
all fields nullable, submitted values unverified. Twelve backend fixtures are SIMULATED.

| Name | Unit | Source / collection | Scope | Interval | Available today |
|---|---|---|---|---|---|
| preparation_seconds | seconds | Manual/CSV/JSON submission, or fixed backend fixture | Owned run, includes staging/preparation | Per run | Demo yes; user-reported optional; actual source unverified |
| transfer_bytes | bytes | Submitted application payload, no NIC/NFS inference | Owned run, entire worker group | Per run | Demo yes; submitted optional; real unverified |
| training_samples_per_second | samples/second | Submitted steady training rate, no auto-derivation | Owned run, full training group | Per run | Demo yes; submitted optional; real unverified |
| execution_seconds | seconds | Submitted total duration including preparation | Owned run | Per run | Demo yes; submitted optional; real unverified |
| metric.mean | Underlying metric unit | Backend arithmetic mean over non-null compatible records | Strategy/cohort, with n/total_runs | On request | Derived demo/submitted separately |
| metric.sample_sd | Underlying metric unit | Backend sample SD, denominator n-1; n<2 null | Strategy/cohort | On request | Derived separately; no significance claim |
| metric.improvement_percent | percent | Ratio of means vs selected positive baseline; direction documented | Compatible strategy/cohort, full metric coverage | On request | Null if invalid/missing/zero baseline |

Metadata: dataset ID/version/exact bytes, workers1–3, cache condition, network,
workload, explicit comparison protocol and one of four strategies. These are declared
conditions, not monitored/verified controls. Origin is simulated or user_reported,
never implicitly measured. Cache condition and strategy are disclosed treatments.
Line x-axis is repeated-run order sorted timestamp/key, not an elapsed training series.

Report metrics reuse earlier catalog semantics and retain source/unit/null/coverage:
cluster resource replay fresh pi01 only; NFS5s client/mount payload/RPC deltas;
Application cache unique verified logical bytes distinct from Linux FS-Cache counters;
job attempt/coordinator and full-rank throughput caveats; synthetic trainer recovery
latencies with physical fault time unknown. Alerts reflect own persisted simulation
clock evaluations (no collection interval/background evaluator), not current Pi health.
No cross-layer total, actual benchmark, physical power or missing synchronization metric
is generated. Reports all carry SIMULATED · DEMO REPORT, input origin retained.

## Phase8 actual coverage — 2026-11-21

This section supersedes earlier live-U proposals for implemented adapters only. Real
agent verification:pi01 PASS; Pi02/Pi03 connection checks PENDING. Sidecar/kernel/NFS
verification on ALL Pis PENDING (not deployed). Local Linux host sampler tested separately;
fixtures/loopback tests prove parsers/contracts, not deployed NFS measurements.
Actual namespace /live, sources agent:piXX and sidecar:piXX, no generic demo metric merge.

| Metric / field | Unit | Source / collection | Scope | Interval | Available today |
|---|---|---|---|---|---|
| node.cpu.utilization | percent | Agent0.2s observation or sidecar/proc/stat delta | node, source-labeled | configured5–60s, default10 | pi01 agent verified; sidecar Pi PENDING |
| per_core[].usage_percent | percent | Sidecar per-core /proc/stat, guest excluded, idle+iowait idle | core/node | sidecar5–60s | Parser/local host verified; Pi PENDING |
| node.cpu.logical_cores | cores | Agent field or sidecar CPU rows | node | polling | pi01 agent; sidecar pending |
| node.memory.total/available/used | bytes | Agent roundedGiB approximate; sidecar meminfo, used=total-available | node/source | polling | pi01 agent; local sidecar host; Pi sidecar pending |
| node.memory.utilization | percent | Agent field or derived sidecar used/total | node/source | polling | Same |
| node.swap.total/used/utilization | bytes/percent | Sidecar SwapTotal/Free; zero total ratio null | node | polling | Local host/fixture; Pis pending |
| node.temperature | Celsius | Agent thermal; sidecar recognized CPU thermal-zone type/temp | node | polling | pi01 agent nullable; sidecar fixture verified, local missing, Pis pending |
| node.uptime | seconds | Sidecar /proc/uptime | node | polling | Local host/fixture; Pis pending |
| node.disk.root.total/free/utilization | bytes/percent | Agent roundedGiB; sidecar confirmed local root statvfs | root filesystem, not cache/NFS | polling | pi01 agent/local host; sidecar Pis pending |
| node.network.rx_rate/tx_rate | bits/second | Selected NIC sidecar counter deltas/monotonic, legacy rates unavailable | configured NIC/node | polling | Local/fixture; Pi sidecar pending |
| network[] RX/TX totals / rates | exact decimal bytes / bit/s | Sidecar proc/net/dev independent per interface | NIC, not NFS or job | polling | Wire counters/local verified; API projects rates; Pis pending |
| sources.* / collector_heartbeat | state/seconds/timestamp | Agent reachability, sidecar capture progress, runtime poll ages/errors/backoff | source/node | polling | pi01 agent verified; others per status; no power claim |
| NFS mount identity/catalog/state | metadata | Sidecar mountinfo/mountstats, namespace scoped | client mount | polling | Fixture; local empty catalog; all Pi NFS PENDING |
| nfs.read.payload_rate / write.payload_rate | bytes/second | Server payload counters4/5 delta/remote monotonic elapsed | client mount only | polling | Fixture/contract verified; Pi NFS PENDING |
| nfs.rpc.operations_rate | operations/second | Completed per-op cohort counter deltas | client mount | polling | Fixture; Pi NFS PENDING |
| nfs.rpc.rtt | seconds | Delta RTT ms→microseconds /delta ops /1e6 | client mount | polling | Fixture; Pi NFS PENDING |
| nfs.rpc.retransmissions_rate / ratio | extra/s /percent | Transmission-op deltas; ratio extras/all transmissions | client mount | polling | Fixture; Pi NFS PENDING |
| live overview CPU/RAM mean | percent | Unweighted fresh-node percentage mean with coverage | approved aggregate | API read cached | pi01 source available, no capacity weighting |

First/reset/gap/missing samples null; no fresh zero for unsupported data. Historical
actual values carry source/capture/quality, failures explicit gaps, last values stale.
Capture replay cannot renew heartbeat freshness. Histories memory-only120points/key,
cleared on restart. Per-core/NIC subrows inherit source freshness. No cross-NIC/mount
sums, source fallback, live cache/job/recovery inference, server-side NFS claim, NFS
payload probe or electrical power metric. Shared-superblock mount aliases may overlap.

## Phase9 application snapshot metrics — 2026-11-21

All below are owner-scoped actual-record projections from explicitly published coherent
snapshots; source-format fixtures PASS, authorized private production verification NOT RUN.
Default disabled without actual owner authorization. Collection is an authorized GET of
current publication, not a background collector; operator publication cadence is external.
Default snapshot freshness30s (5–300 configurable); captured_at is never trainer time.
This section supersedes earlier unsupported live application proposals, not Phase8 NFS.

| Name / API field | Unit | Source | Collection method | Scope | Sampling interval | Available today |
|---|---|---|---|---|---|---|
| dataset id/version/files | metadata | storage_datasets/versions/manifests/entries/artifacts | Whitelisted in-memory SQLite from hash-bound sealed registry image | Exact owner + immutable dataset version | GET/new operator capture | Adapter fixture verified; real provision NOT RUN |
| required_bytes / unique_files | bytes / files | Validated canonical digest/SQL/artifact binding | Unique SHA256+size, aliases deduplicated | Dataset unique content, not FS capacity | GET | Same; partial metadata null |
| workers[].cached_bytes | bytes | Trusted cache_registry full session/entries | Whole-file VERIFIED digest+size only | Dataset/worker/application cache | GET; original15s heartbeat/session freshness | Same; offline/stale/unknown null |
| workers[].coverage_percent / complete | percent / boolean | Required unique content + verified inventory | Derived verified bytes/positive total; complete requires every object including zero-byte presence | Dataset/worker advisory locality | GET | Same; not placement eligibility |
| files[].cached_bytes / status | bytes / state | Whole-file manifest and inventory | Verified entire object or known uncached; invalid/stale unknown | Dataset/file/worker, aliases same content | GET | Supported; never claimed partial chunks |
| chunk_coverage | bytes | No trusted source range/digest map | No extrapolation | Dataset/file/worker | None | NOT_INSTRUMENTED |
| hit_counts / miss_counts / hit_ratio | count / percent | No application lookup event source | No inventory-to-hit conversion | Application cache only | None | NOT_INSTRUMENTED |
| eviction_history | events | Registry membership events insufficient for object/cause history | No CACHE_REMOVED-to-eviction inference | Application cache | None | NOT_INSTRUMENTED |
| job status/type/timestamps/retry metadata | state / UTC seconds / count | jobs with owner | Whitelisted exact-owner SQL projection | Owned job; recorded state only | GET | Adapter verified; real provision NOT RUN |
| attempts / ranks | metadata | job_attempts/job_ranks | Owner-bound child read | Job/attempt/retry/rank/worker | GET | Supported nullable/optional tables; no fake ranks |
| summaries[].final_loss | loss, workload defined | Supported examples' summary.json | Approved bounded owner/job JSON, known profile | Published final report/rank, attempt unknown | GET/new captured artifact | Optional; NOT_INSTRUMENTED when absent |
| summaries[].final_mse | squared error | checkpoint_project summary.final_mse | Dedicated field, no rename to generic loss | Published final report | GET | Optional; fixture verified |
| summaries[].accuracy_percent | percent | classification/DDP training_accuracy fraction | Valid fraction*100 | Published final report/rank, not arbitrary user metric | GET | Optional, absent null |
| summaries[].training_steps | steps | Supported final training_steps | Valid integer only | Published final report, not samples | GET | Optional |
| summaries[].loop_seconds / program_seconds | seconds | summary timing scope final_attempt | Copy recorded monotonic duration | Report/rank final loop/program, not all retries | GET | Optional |
| summaries[].samples_per_second | samples/second | DDP samples_processed_per_rank + timing.training_loop_seconds | Derived samples/positive duration | Published rank final loop only; includes synchronization/delays | GET | Supported where both exist; no full-group reduction |
| timing values | seconds | Existing schema1 results/system-timing.json | Approved snapshot of recorded report, not builder | Owned job; final DDP duration max rank, never sum | GET | Optional |
| history epoch/loss/accuracy | epoch / loss / percent | Exact tiny_cnn_train Worker/Epoch/Loss/Acc log | Strict bounded per-file rank parser; monotonic epochs | Owned job/rank/published file; attempt unknown | GET, epoch order (no wall time) | Supported profile; missing/incompatible NOT_INSTRUMENTED |
| history timestamps / global step / attempt | UTC seconds / steps / identity | Not present in supported log | Never inferred from capture/epoch | Per sample | None | NOT_INSTRUMENTED/null |
| synchronization_seconds | seconds | No collective span timing | No boolean-to-time conversion | Job/rank/group undefined | None | NOT_INSTRUMENTED |
| checkpoint journal phase/step/bytes/times | state / steps / bytes / UTC seconds | hybrid_checkpoint_publications | Exact owner/job safe scalar projection | Publication/attempt, not trainer restore | GET | Optional; absent table NOT_INSTRUMENTED |
| recovery event headers | labels / UTC seconds | recovery_events | Owner-bound id/type/node/time; no arbitrary details_json | Job event, not physical fault/power | GET | Optional |
| scheduler decisions/reasons | records/text | In-memory global diagnostic lacks durable owner/job/time binding | Never rerun selector or infer from allocations/queue reason | Historical owned job unavailable | None | NOT_INSTRUMENTED |
| sources status/capture/age | state / UTC seconds / seconds | Hash-bound publication descriptors | Stable read/hash/schema + capture-age validation | Source/generation, not worker health | GET | Adapter verified; defaults closed |

No cross-layer counts/byte totals: application cache is distinct from Linux FS-Cache and
NFS storage. Locality reflects recorded fresh inventory proof, not real-time connectivity
or measured transfer savings. Source stale lists withhold private rows; worker stale
coverage null, not zero. No actual experiment/report fabricated from snapshot fixtures.
Future instrumentation fields and auth/coherence gates: [LIVE_APPLICATION_DATA](LIVE_APPLICATION_DATA.md#unavailable-instrumentation-and-future-work-not-implemented-in-main-project).


## Phase10 monitoring-overhead evidence — 2026-11-29

These are actual **local monitoring-process** measurements, never simulated worker metrics
or Pi results; no telemetry endpoint/collector was added for them. Full method/sample-size
limitations and exact values in TEST_RESULTS and var/phase-10/performance/latest.json.

| Name | Unit | Source/method | Scope | Interval | Availability |
|---|---|---|---|---|---|
| monitor.cpu.one_core_percent | percent | Owned process /proc stat tick delta / measured wall interval | Laptop monitor process, demo/live/hybrid fixture modes | Single3s warm idle window | Measured locally; not sustained SLO/Pi CPU |
| monitor.rss_bytes | bytes | Owned process RSS pages * page size | Laptop monitor process | Before/after scripted sequential read load | Measured locally |
| monitor.database_bytes | bytes | Fresh own schema3 file stat | One monitoring mode DB | Once/run |120KiB demo/hybrid,112KiB live fixture; not growth cap |
| monitor.api.latency / payload | milliseconds / bytes | n8sequential local HTTP reads, wall clock/body length | Endpoint/mode, fixture-only sources | Per request/run | Local medians/max; no production guarantee |
| monitor.history.gzip_bytes | bytes | One negotiated synthetic NFS24h response | HTTP wire body, not NFS traffic | Once/run |~85KB vs~1.91MB decoded; no real data savings claim |
| local_sampler.duration | milliseconds | Local LinuxSampler calls n10 | Laptop only, not a Pi | Rapid validation calls |~2msmedian; Pi overhead NOT RUN |
| chart.dom_nodes | DOM elements | Read-only browser DOM count | NFS24h6charts/1734points | Before/after table lazy render |9212→3968; no FPS claim |

Live history remains120points/key memory-only; persistent experiments/alerts/simulator
records indefinite/no automatic pruning. Source metric units/provenance/epoch semantics
unchanged. File/page/RSS/loopback measurements do not establish Pi/NFS/server readiness.


## Resumed Phase6 UI and alert evidence — 2026-11-29

All current Phase6 sources are explicitly simulated monitoring-local records; no actual
power sensor/ESP32 connection/alert collector added. UI never equates heartbeat/electrical
power or joins this local scenario to other independent dashboard replays.

| Name / field | Unit | Source/method | Scope | Interval | Available today |
|---|---|---|---|---|---|
| connectivity / agent_health | state | Persisted demo_nodes and deterministic scenarios | Demo worker | Explicit evaluation/action | Functional demo UI, actual use /live separately |
| demo ESP32 status | state/null | Existing demo_nodes fixture | Demo worker | Persisted fixture | Simulated; actual NOT_INSTRUMENTED |
| simulated_power_state | state | Allowlisted own-DB SIMULATED action | Demo card only | On action | Demo-admin only; real electrical state always unknown |
| recovery events/attempts/migrations | events/steps/UTC seconds | Persisted local simulator | Fake demo job/worker | On action/offline evaluation | Functional timelines; copy !=restore |
| CPU/RAM/temp/disk/cache threshold observations | percent/Celsius | Backend deterministic alert_demo | Worker/rule/source |10simulated seconds per explicit step | Demo only; no hardware sampled |
| offline/NFS mount/collector failure | boolean | Backend deterministic scenarios | Worker/mount/collector | Same |8rules covered; unknown/stale not a healthy0 |
| pending duration / clear duration | seconds | Consecutive valid simulation samples | Rule/source/entity/origin | Same | Hysteresis/dedup/epoch/gap rules persisted |
| active/resolved/unacknowledged counts | count | Authorized SQLite alerts projection | Global demo-admin local scope | On read/mutation refresh | Local notifications, not external delivery |
| ack / lifecycle history / rule revision | state/count/UTC seconds | CSRF/admin own-DB operations | Alert instance/rule | On mutation/read | Persistent; critical resets ack, config change not health recovery |

No actual hardware readiness claim; no live evaluator or automatic retention added.

# Monitoring API contract — v1

Updated2026-11-29 (Asia/Dhaka). **Phase10 hardens existing APIs; no integration installed. Phase9 adds owner-only /live/application snapshot adapters; default closed.
Phase8 node/NFS APIs and independent bearer roles remain separate. Existing dashboards/experiments/reports remain synthetic
or user-reported; they are not actual adapters. Resumed Phase6 is now complete for demo recovery/alerts. Current
Phase9/8 appendices supersede earlier future live proposals; original APIs unchanged.**
Origin: `http://127.0.0.1:8091`; prefix: `/api/monitoring/v1`.
This is the monitoring API, distinct from original portal/worker APIs documented
in PROJECT_CONTEXT. JSON is UTF-8; envelope timestamps are UTC RFC3339 with `Z`; application record times use explicitly named UTC Unix seconds.

## Response envelopes

Implemented health/capability shapes under the existing envelope:

- `/health`: `data={status:"ok",service:"monitoring-lab"}`. This is service
  liveness only, not database readiness, worker health or cluster availability.
- `/capabilities`: data has mode demo|live|hybrid, phase10 and additive feature flags.
  Demo replay flags are enabled in demo/hybrid; recovery actions/alert evaluator remain
  demo-only. live_monitoring/application_adapters describe supported API surfaces;
  collectors/live_sources mean explicitly configured Phase8 node sources, not readiness.
  application_sources_configured is configuration only, not authorization/source health.
  alert_ui/recovery_ui are true; persistent_live_history/integration_enabled remain false. authentication
  describes synthetic session availability; real bearer policies remain independent.
- Health/capabilities are public, no session cookie; meta.partial=false,next_cursor=null,
  warnings=[]. Request IDs generated32hex and X-Request-ID. No-store/nosniff/CSP headers.
  Dated phase sections below retain historical contracts; Phase10/9/8 appendices govern
  current additions and mode/authorization boundaries.
- Implemented errors: NOT_FOUND/404, METHOD_NOT_ALLOWED/405 (preserves Allow),
  BAD_REQUEST/400, PAYLOAD_TOO_LARGE/413, INTERNAL_ERROR/500 and
  FRONTEND_UNAVAILABLE/503 when compiled SPA assets are missing. Generic error
  messages do not disclose paths or exception detail; 500/503 are retryable.
- SPA browser deep links use the same HTML document; React renders a not-found
  view on unknown page routes. API/asset misses never receive SPA HTML fallback.

All responses preserve the Phase 0 v1 envelope. Phase 2 enables only explicitly
simulated data and synthetic identities. No original system operation is enabled.

Success example (synthetic illustration, not a real response):

```json
{
  "api_version": "1",
  "request_id": "req-demo-001",
  "mode": "demo",
  "generated_at": "2026-11-18T16:00:00Z",
  "data": {"nodes": []},
  "meta": {"partial": false, "next_cursor": null, "warnings": []}
}
```

Every successful JSON endpoint uses this envelope, including paginated lists.
Lists use `data.items` except explicitly named overview/summary collections.
`meta.partial:true` identifies incomplete source coverage, with bounded warning
codes/source IDs; source failures cannot be hidden behind empty lists.

```json
{
  "api_version": "1",
  "request_id": "req-demo-002",
  "mode": "live",
  "generated_at": "2026-11-18T16:00:00Z",
  "error": {
    "code": "SOURCE_UNAVAILABLE",
    "message": "Job observations are unavailable.",
    "retryable": true
  }
}
```

Status codes: 200 success (possibly partial), 400 invalid query, 401 no valid
session, 403 forbidden role/CSRF, 404 unknown or other owner's entity, 405 method
not allowed, 429 bounded rate limit, 503 required source unavailable, 500 generic
internal error. Never expose paths, SQL, tokens, original errors or stack traces.
Keep user-safe messages separate from restricted local diagnostics.


## Implemented Phase 2 demo contracts

All paths use the prefix above. Only /health, /capabilities and /auth/session are
public. Data routes require the monitoring demo session; absent session is 401.
In live mode all data/login routes return 503 SOURCE_UNAVAILABLE without simulated
fallback; /auth/session returns principal=null, csrf=null and no demo identities.
Other proposed routes in the table below remain unimplemented.

- GET /auth/session: initializes a synthetic demo-student session if absent, never
  admin. Returns data={principal:{id,role,owner,name},csrf,demo_identities:[...]};
  identities are the fixed demo-student, demo-peer, demo-admin allowlist.
- POST /auth/login: body exactly {identity:<allowlisted id>}, X-CSRF-Token required;
  explicit demo-admin switch is permitted only in demo mode. Returns principal
  and rotated csrf. Ten changes/minute per process maximum. Arbitrary role/owner
  claims are rejected. These are demonstrations, not real credential verification.
- POST /auth/logout: existing demo identity and CSRF required; clears session and
  returns {ok:true}. Data reads are 401 until bootstrap initializes a new student.
- GET /overview?at=<optional RFC3339>: data={snapshot_at,origin,source,nodes,
  summary,recent_events,jobs}. Summary includes configured_workers=3,
  online_workers=2 (includes stale), offline_workers=1, stale_workers=1,
  fresh_workers=1, running_jobs, queued_jobs, job_scope and metrics.
  Counts/job rows/events are owner-filtered for students and global for demo-admin.
  CPU/RAM/network aggregates cover fresh pi01 only, with coverage=1/3 and partial=true.
- GET /nodes?at=...: data={items:[Worker],snapshot_at,origin}.
- GET /nodes/<id>?at=...: data={node,snapshot_at,origin,processes,storage,nfs_mounts,
  logs,jobs,job_scope,restricted_sections,detail_state}. Valid IDs pi01/pi02/pi03;
  unknown IDs are 404. Worker has id/model/architecture/cpu_cores/memory_bytes,
  state (online/stale/offline), allocation_state,last_seen_at,snapshot_at,
  origin/source and a metric map keyed by catalog names. Node state is a demo
  reporting condition, not physical power state. Allocation state remains separate.
- Processes/storage/NFS/logs are null for students (restricted_sections lists them).
  Admin gets bounded synthetic arrays, empty for offline worker. All rows carry
  origin=simulated and demo_only=true. Node jobs remain owner-filtered for students.
  No processes, mounts or logs are read from any OS/worker/original filesystem.
- GET /metrics/latest?name=...&scope=node|cluster&entity_id=...&at=...:
  data={items:[Metric],snapshot_at}. Latest stale pi02 retains its last value and
  age=90; missing thermal/offline metrics have value=null. No zero substitution.
- GET /metrics/history?name=...&scope=...&entity_id=...&from=...&to=...&step_seconds=...:
  data={items:[Metric],name,scope,entity_id,origin,from,to,step_seconds,
  aggregation:"sample",snapshot_at,coverage}. Requires timezone-aware from/to,
  0<duration<=24h, both within the last 30 days, no future beyond 5-second tolerance;
  integer step 5–3600 and at most 2000 points. Samples are anchored to to so the
  final point matches that snapshot even when Unix time is not divisible by step.
  Defaults step=5. Duplicate/unknown query parameters are 400. Longer aggregated
  histories, pagination and exports remain future work.
- Optional history source_id must be demo-v1. origin accepts simulated/actual/unknown;
  actual/unknown filters return empty items rather than relabeling synthetic data.
  scope=node uses catalog node names in demo.UNITS; cluster supports the four new
  CPU/RAM/network names listed in METRICS_CATALOG, entity_id=cluster.

Every sample follows the metric payload below. History additionally has sample_at
for the requested slot even when observed_at is null (gap); age/status indicate
measurement age relative to the snapshot. Historical retained samples may be stale
and still have values; a reporting gap has null. Charts never bridge null samples.
pi03 gaps cover the final five minutes; pi02 gaps the final 90 seconds of each
requested replay window. This is a deterministic window-relative demo scenario,
not persistent evidence of a physical outage. Same query/snapshot gives same data.
Snapshots use 5-second clock buckets. `at` accepts the last 30 days and aligns down
to 5 seconds; frontend passes one backend snapshot across inspector/history calls.
Derived samples carry synthetic input IDs and coverage; no stale/offline zeros.

Demo cookies have a distinct name/path, HttpOnly/SameSite Strict, mode-bound signed
identity, 8-hour lifetime, no per-read cookie refresh; keys are 0600 files beside
monitoring-owned DBs. Auth changes rotate CSRF. Role changes clear old UI data.
Real credentials, durable user/admin grants and trusted original-owner mapping
are deferred; no demo identity is a live principal. Extra errors include
AUTHENTICATION_REQUIRED/401, CSRF_REQUIRED/403, RATE_LIMITED/429 and
SOURCE_UNAVAILABLE/503. No session or role is shared with the original portal.

## Routes and authorization

All paths below are relative to the prefix. `Student` always means only trusted
mapped owner data; `Admin` explicitly grants global views. No role is chosen by a
query/header/body claim. Policy applies to counts/labels/history/cursors as well as rows.

| Method/path | Access | Proposed data |
|---|---|---|
| GET `/health` | Public | Service liveness/status only; no node/source/job detail |
| GET `/capabilities` | Public | Mode, API version, supported feature names; no source paths/IPs |
| GET `/auth/session` | Public bootstrap | Own principal/role/owner or null, mode, local CSRF token |
| POST `/auth/login` | Bootstrap CSRF + rate limit | Fixed demo identity now; live credentials future; returns own principal/role and rotated CSRF |
| POST `/auth/logout` | Authenticated + CSRF | Invalidates this monitoring session only |
| GET `/overview` | Student/Admin | Own job-state counts + safe aggregate capacity; admin may receive global counts |
| GET `/nodes` | Student/Admin | Student: id, observed state, capacity/resource metrics only; admin adds approved diagnostics |
| GET `/nodes/<node_id>` | Student/Admin | Same projection rules, source timestamps and freshness |
| GET `/jobs` | Demo Owner/Admin, implemented | Authorized items: id, name, owner when allowed, state, display phase, node/rank summary, timestamps/retries |
| GET `/jobs/<job_id>` | Demo Owner/Admin, implemented | Job/attempt/rank projections and source coverage, sanitized messages |
| GET `/jobs/<job_id>/checkpoints` | Demo Owner/Admin, implemented | Bounded committed/candidate metadata, steps/sizes/times and restore evidence; no tensor/file download |
| GET `/jobs/<job_id>/events` | Demo Owner/Admin, implemented | Authorized sanitized event timeline, original event type and recorded time |
| GET `/metrics/latest` | Student/Admin | Authorized metric samples from METRICS_CATALOG |
| GET `/metrics/history` | Student/Admin | Authorized bounded series with origins/windows/aggregation stated |
| GET `/admin/sources` | Admin | Adapter enabled state, last attempt/success, coverage/status, sanitized diagnostics |
| GET `/admin/queue` | Admin | Global recorded queue/reservations, distinct from a recomputed scheduling decision |
| GET `/admin/storage` | Admin | Inventory, coverage and transfer observations with freshness limits |
| GET `/admin/cache` | Demo Admin, implemented | Application dataset/worker/locality/eviction projections and separate FS-Cache fixtures |
| GET `/admin/cache/datasets/<id>` | Demo Admin, implemented | Dataset version and worker file/chunk evidence with explicit coverage/estimate basis |
| GET `/admin/nfs` | Demo Admin, implemented | Filtered client-mount snapshot, counters, health, topology metadata, comparison and derived metrics |
| GET `/admin/nfs/history` | Demo Admin, implemented | Six bounded per-mount/selection metric series, coverage and reset gaps |
| GET `/admin/nfs/schema` | Demo Admin, implemented | NFS counter units/encoding, derived units, collector interface and limits |
| GET `/admin/recovery` | Admin | Global job recovery/event summaries; no control operations |
| GET `/admin/power/nodes` | Admin | Existing ESP32 observations and original source mode per signal |
| GET `/admin/power/history` | Admin | Recorded requests/receipts/recovery observations; no replay or wake |
| GET `/exports/metrics` | Student/Admin | Same authorized query as history; JSON envelope or bounded CSV attachment |

CSV exports repeat `origin`, `calculation`, status, source, entity, observation and
collection times in each row; escape spreadsheet formula-leading text cells.
Set no-store on user/metric responses and attachment naming without user-provided paths.

No monitoring endpoints submit, cancel, hold, release, retry, stage, restore,
renew, wake, pulse, publish, enroll or change original data. Mode/source configuration
is operator-owned startup configuration, with no public mutation endpoint.

## Query bounds

- Lists: `limit` default 50, range 1–100; opaque `cursor`, no offset over unbounded
  scans. Bind cursors to mode, identity/role, query and source generation; they are
  pagination tokens, never authorization. Return `next_cursor:null` at end.
- Job list optional filters: `status` and known `node_id`, validated enum/identifier.
  No `owner` override for students. Admin owner filtering remains explicitly authorized.
- Latest/history: one catalog `name`, `scope`, `entity_id`, optional allowlisted
  `source_id`/`origin`. Job-scoped series require authorized `job_id`; rank number
  alone is never an identity. Infrastructure source labels remain admin-only.
- History/export: required `from`, `to`; `from < to`, maximum 24 hours in Phase 2 (30-day aggregated queries remain future work); `step_seconds` 5–3600 with at most 2,000 output points per
  series. Reject invalid ranges; do not silently drop provenance or mix sources.
- Downsample gauges by stated aggregation; counters use reset-aware deltas per
  identity; states use explicit transitions. No interpolated availability or
  recovery confirmations. Missing samples stay gaps.

## Metric payload

Example is synthetic and demonstrates the proposed shape:

```json
{
  "name": "node.cpu.utilization",
  "kind": "gauge",
  "unit": "percent",
  "value": 34.2,
  "scope": "node",
  "entity_id": "pi01",
  "dimensions": {},
  "origin": "simulated",
  "calculation": "observed",
  "status": "fresh",
  "source": {
    "id": "demo-workers",
    "adapter": "demo",
    "schema_version": "1",
    "source_mode": "demo"
  },
  "observed_at": "2026-11-18T16:00:00Z",
  "collected_at": "2026-11-18T16:00:00Z",
  "age_seconds": 0,
  "stale_after_seconds": 15,
  "window_seconds": 0.2,
  "reset_id": null,
  "input_sample_ids": [],
  "quality_flags": []
}
```

- `name`/unit/scope follow the catalog; kind is `gauge`, `counter`, `state`, or
  `duration`. Values are finite number, boolean, enum string, or null, with a
  catalog-specific scalar type. No NaN/Infinity or arbitrary nested raw payloads.
- `origin` is `actual`, `simulated`, or `unknown`. `actual` includes recorded real
  historical observations, not a claim of current freshness. A derived sample
  inherits simulated origin if any required input is simulated; unknown input
  origin propagates unknown. Keep sources separate rather than combining modes.
- `calculation` is `observed` or `derived`. Derived samples include input sample
  IDs or a bounded lineage reference and calculation/window metadata. Derived
  collection latency uses the actual monitor clock even in a demo process and
  must be labeled as monitor scope, not simulated worker telemetry.
- `status`: `fresh`, `stale`, `unavailable`, `error`. Missing measurement uses null
  plus unavailable/error; a previously observed stale value can remain with its
  old observation timestamp. Do not carry it forward as fresh or plot as zero.
- `observed_at` is the measurement/capture time; nullable when unknown.
  `collected_at` is when monitoring received it. Importing an old snapshot must not
  reset observation time. Unknown/future source times get quality flags and cannot
  claim freshness. `age_seconds` may be null with unknown/invalid source time.
- Default stale thresholds: resources 15 seconds, polled records 30 seconds,
  power heartbeat from original declared TTL (30 seconds by checked-in default),
  historic terminal records not freshness-gated as current telemetry. Persisted
  inventory TTL/last-seen limits can expire sooner and always take precedence.
- `window_seconds` describes rate/measurement window; null when unknown.
  `reset_id` is required for counters when known, e.g. worker boot/cache session;
  otherwise never infer a cross-restart rate. Never expose lease/token secrets as IDs.
- `dimensions` permits only validated catalog labels (e.g. rank or job_state),
  with authorized job/owner bindings enforced internally. Raw URLs, paths, keys,
  worker current-job objects and arbitrary student strings are not metric labels.
- `source_mode` preserves `mock`/`mqtt` for original power data. A live monitoring
  process can observe simulated original mock receipts; it must label those as
  simulated and separately label any actual health probe. Process mode is not provenance.

## Source/worker mapping and authentication boundary

Worker responses are untrusted JSON with bounded sizes/types. Configured node ID
is authoritative; a conflicting reported ID is a source error. Do not accept redirect
targets or URLs from responses. Only reviewed resource fields are projected; the
raw worker API has no portal owner policy. Node BUSY never exposes another owner's ID.

Original portal response shapes (`{jobs,nodes,dispatcher_running,limits,timestamp}`,
`{schema_version,workers,...}` for admin storage, `{mode,simulated,nodes,...}` for
power) are input adapter contracts, not monitoring response formats. Their role
checks must be respected. An authenticated read mechanism is unresolved; adapters
remain disabled until access is provisioned without changing original state.

Monitoring cookies use a unique name/key/path and are mode-bound. CSRF is required
even for demo login; demo identities are synthetic and cannot create a live session.
Live accounts/role grants are managed only in monitoring-owned storage. A trusted
operator mapping binds a student principal to existing owner IDs; missing mapping
denies access. No shared original session key, copied password database, implicit
SSO, client-selected owner, wildcard CORS or credential-bearing query strings.

## Compatibility and acceptance

Additive v1 fields may be ignored by clients. Renamed fields, changed meanings or
units, and authorization changes require an explicit decision/version update.
Test frozen examples/normalizers and permission matrices in Phase 2 onward.
Only routes explicitly marked implemented above exist today; pagination/exports,
real-account auth and all live metric access remain future contracts.

## Phase 3 implemented NFS contract — 2026-11-19

All three NFS endpoints require a signed **demo-admin** session: anonymous 401,
student 403 ADMIN_REQUIRED. Live mode returns 503 SOURCE_UNAVAILABLE before any
collector is constructed, regardless of the incoming cookie. GET only; no control
operations. The general /metrics/latest and /metrics/history endpoints do not
accept NFS scopes/names and cannot bypass this boundary. All v1 envelopes remain
compatible; capabilities advances to phase=3 with additive nfs_dashboard flag.

### Requests and limits

- GET /admin/nfs: optional scenario, worker_id, mount_id, state, step_seconds, at.
  Scenario defaults healthy; valid values healthy, slow_server,
  retransmission_spike, unavailable_mount, missing_rpc, counter_reset.
  worker_id is pi01|pi02|pi03; mount_id is one of pi01-inputs, pi02-inputs,
  pi03-inputs, pi01-scratch. state is mounted|unavailable. Filters intersect.
  at defaults to the backend five-second clock bucket and uses the existing
  timezone-aware last-30-days/future-5s validation and bucket alignment.
- GET /admin/nfs/history: same filters and scenario, required timezone-aware from/to,
  optional step_seconds. 0 < duration <=24h, both timestamps within last30days and
  future tolerance5s; at most **1000 points per series** (stricter than general
  history's 2000). Integer step5–3600s, default5s. Samples anchor to to, preserving
  fractional timestamps, so the final sample equals a matching snapshot's window.
  The first grid point is >=from. Each point derives counters from [t-step,t].
- GET /admin/nfs/schema accepts no parameters. It returns schema_version=1,
  scope=client_mount, counter_encoding, counter_units, derived_metrics,
  collector_interface, live_collector_available=false and semantics descriptions.
- Duplicate/unknown parameters, bad identities/scenarios/steps or oversized history
  return BAD_REQUEST/400. No URLs, hostnames, filesystem paths or source override
  can be supplied. Filtering uses catalog IDs, never filesystem access.

Frontend ranges15m/1h/6h/24h use steps15/30/120/300s. It requests the snapshot with
that step, then history ending at the exact snapshot_at and with identical filters.
Thus cards equal the final chart point. NFS refresh is manual; there is no live
polling. Browser query parameters additionally include range; they are not API parameters.

### Snapshot and history data

Snapshot data includes schema_version=1, origin=simulated, source_id=demo-nfs-v1,
role=client, scenario/label, snapshot_at, window_seconds, filters, mount_catalog,
mounts, summary, server, worker_comparison and topology. Each mount row includes
mount_id/worker_id/server_id, export, mount_point, namespace_id, access(ro|rw),
filesystem, role=client, state, health, observed_at, counter_epoch, counters and
six normalized derived metrics. Catalog contains all4 mounts despite filtering.

summary contains configured_mounts=4, selected_mounts, mounted, unavailable,
missing_rpc_mounts, health and metrics. Health describes **selected client
observations**: all unavailable -> unavailable; any degraded/unavailable -> degraded;
otherwise any missing -> unknown; all measured healthy -> healthy; empty -> unknown.
Demo degradation thresholds are RTT>0.1s or retry fraction>5%; these are fixture
presentation thresholds, not an alert policy or proof of server failure.
missing_rpc_mounts counts absent raw RPC counters, not idle intervals.

server has role=server, status=not_measured, server_metrics_available=false,
synthetic identity/exports and an explanatory note. No server CPU, capacity, RPC
counter, probe or reachability measurement is invented. topology contains this
metadata, all3 clients and edges for selected mounts. worker_comparison returns
all3 workers with selected_mounts and the same covered aggregation rules; empty
selection gives null metrics rather than measured zeros. This independent NFS
scenario does not overwrite or establish health in Phase 2's cluster replay.

History data includes schema_version, origin/source_id/role, scenario, snapshot_at,
from/to, step_seconds, mount_ids, aggregation=sum_rates_weighted_rtt and series.
series is an array of six History objects with name, scope, entity_id, origin,
from/to, step_seconds and items:[Metric]. Filters choose mounts by state **at to**;
the same mount selection is retained through the historical range.

### Cumulative counters and derivation

Internal NfsSample carries a client NfsMount identity, actual observed_at epoch
seconds, counter epoch, mounted/unavailable state, origin, source ID and exactly
these nullable unsigned64 counters. JSON counters are **unsigned decimal strings
or null**, preserving values larger than JavaScript's safe integer limit.

| Counter key | Unit | Meaning |
|---|---|---|
| read_payload_bytes_total | bytes | NFS READ payload received for this mount |
| write_payload_bytes_total | bytes | NFS WRITE payload sent for this mount |
| rpc_operations_total | operations | Completed logical RPC operations |
| rpc_transmissions_total | transmissions | All attempts for the same completed RPC cohort |
| rpc_rtt_microseconds_total | microseconds | Sum of measured RPC RTT durations |
| rpc_rtt_observations_total | observations | Denominator corresponding to cumulative RTT |

READ/WRITE payload is not interface-wide Ethernet traffic, RPC header bytes,
application syscall bytes, cache hit bytes or verified-copy throughput. READ-only
inputs have write deltas0; the additional writable scratch mount is purely synthetic.
Each metric retains origin=simulated, calculation=derived, source.adapter=demo_nfs,
source.id=demo-nfs-v1, canonical units, sample/observation/collection timestamps,
status, age, window_seconds, reset_id and bounded input_sample_ids. Lineage includes
mount, scenario-specific counter epoch and full-precision window timestamps.
Scope is mount/entity_id=<mount_id> for one selected mount, otherwise
nfs_selection/entity_id=nfs-selection. dimensions contains mount_ids,
covered_mounts and selected_mounts. Aggregated reset_id is null for multiple mounts.

Let dt=current.observed_at-previous.observed_at and Δ be nonnegative counter delta:

- READ/WRITE payload rates = Δpayload / dt, bytes/second (UI MiB/s).
- RPC operation rate = Δoperations / dt, operations/second.
- Mean RTT = ΔRTT_microseconds / ΔRTT_observations /1e6, seconds (UI ms).
  Zero observations -> null; never sum/average mount RTT means.
- Extra transmissions = Δtransmissions - Δcompleted_operations. Counters must
  describe the same completion cohort. Negative extras -> null/invalid_counter_relation.
- Retransmission rate = extras/dt, retransmissions/second (UI retries/s).
- Retry fraction = 100*extras/Δtransmissions, percent. Zero transmissions -> null.
  This differs from nfsiostat's retransmissions/operations percentage.

Missing baseline, changed mount/source/origin/namespace identity, changed epoch,
non-increasing time, oversized sample gap or an unavailable endpoint makes the
window null. A decreased or missing individual counter nulls its dependent metrics;
unaffected counters can still derive valid values. The next valid pair after a
reset recovers. Direct derive_window max_gap_seconds defaults7200; views bound it
to twice the requested step. No wraparound inference or interpolation.
Quality flags include no_baseline, scope_changed, non_increasing_timestamp,
sample_gap, counter_reset, mount_unavailable, missing_counter,
invalid_counter_relation and no_activity.

Selection/worker rate aggregates sum only valid aligned mount windows. RTT uses
sum Δduration/sum Δobservations; retry fraction uses sum extras/sum transmissions.
Duplicate mounts or mixed timestamps/windows/sources/origins are rejected.
Coverage is per metric; incomplete coverage adds partial_coverage; all missing is
null/no_observations, never0. History propagates reset/missing reasons from mounts;
a reset of one mount may leave a partial aggregate from other valid mounts.
Snapshot meta.partial reflects incomplete metric coverage; warnings include
SIMULATED_NFS_CLIENT_DATA and SERVER_COUNTERS_NOT_MEASURED. History always warns
SIMULATED_NFS_CLIENT_DATA and reports coverage/flags in each sample.

NfsCollector.sample(requested_at)->tuple[NfsSample,...] is a structural protocol,
with DemoNfsCollector its only implementation. requested_at is a replay clock;
a future adapter must return genuine capture time, not backdate live observations.
No procfs/mountstats parser, live registration, mount/SSH/probe or DB persistence is
implemented. A future parser must verify kernel/version and transport/RPC accounting
before adapting counters; it cannot treat missing RPC counters as zeros.

## Phase 4 implemented Cache Explorer contract — 2026-11-19

Only synthetic demo-admin sessions can read cache infrastructure. Anonymous401,
student403 ADMIN_REQUIRED, live503 SOURCE_UNAVAILABLE before constructing an adapter.
The general metrics routes reject cache scopes/names and cannot bypass this policy.
GET only; no eviction, repair, enrollment, inventory POST or arbitrary URL/path/SQL.
Capabilities.phase=4 adds demo-only cache_explorer. Existing v1/NFS contracts unchanged.

- GET /admin/cache?scenario=distribution&at=<optional RFC3339>: bounded snapshot of
  application cache, independent FS-Cache fixtures and NFS provenance link metadata.
- GET /admin/cache/datasets/<id>?scenario=...&at=...: one dataset version and full
  per-worker file/chunk evidence. Unknown dataset404. Registry failure503
  CACHE_REGISTRY_UNAVAILABLE. The frontend sends the master snapshot_at on detail
  requests and rejects mismatched snapshot/scenario/dataset/provenance.
- Allowed scenario values: distribution(default), verified_chunks, missing_metadata,
  eviction, registry_unavailable, stale_inventory. Optional at uses the existing
  last30days/future5s timezone-aware validation and five-second bucket alignment.
  Unknown/repeated query parameters are400; there is no live source selection.
- Fixed demo catalog IDs:demo-502, demo-chunks, demo-shared, demo-unknown.
  Browser /cache and /cache/datasets/:dataset use scenario, module=application|fscache,
  worker_id for evidence selection and q (client-side list/matrix search, max80chars).
  These browser selection parameters are not accepted by the API.

Snapshot data={schema_version:1,origin:simulated,snapshot_at,scenario,scenarios,
application,fscache,nfs,cross_layer_total_bytes:null,cross_layer_savings_bytes:null,
warnings}. Every source/layer remains explicit; there is no additive cache-layer total.

application={layer:application_cache,label:Application cache,source_id:demo-cache-v1,
origin:simulated,registry_status:available|unavailable,observed_at,datasets,workers,
evictions,usage_basis,estimate_basis}. Registry failure returns200 with meta.partial=true,
observed_at=null, empty collections plus unavailable/reason; **these empty arrays
are not an empty-cache or zero-coverage observation**. FS-Cache stays independently
available. Unknown dataset evidence also makes meta.partial true. Snapshot warnings
include SIMULATED_CACHE_DATA, LAYERS_NOT_ADDITIVE, PHYSICAL_CACHE_ALLOCATION_UNKNOWN,
and conditional CACHE_REGISTRY_UNAVAILABLE / INVENTORY_NOT_FRESH.

Dataset projection: id/name/version/manifest_sha256/manifest_complete, origin/layer/
source_id/observed_at, required_bytes, logical_file_paths, unique_objects,
cached_workers(fully complete only), partial_workers, unknown_workers and workers.
Each worker cell has worker_id/inventory_status, required_bytes, cached_bytes,
proven_lower_bound_bytes, coverage_percent, complete(bool|null), coverage_state
(complete|partial|missing|unknown), unique_objects/complete_objects, local_bytes,
remote_required_bytes, transfer_savings_estimate_bytes and estimate_basis.
Detail adds files to each cell: path, paths(aliases), sha256, size_bytes,
cached_bytes, proven_lower_bound_bytes, complete, coverage_state, proof
(none|whole_file|verified_chunks), verified_ranges and quality_flags.
Raw inventory/chunk reports are not browser-controlled mutation payloads.

### Evidence and arithmetic

CacheRegistryAdapter.snapshot(requested_at)->CacheRegistrySnapshot is a structural
protocol; DemoCacheRegistryAdapter is its only implementation. A future reader must
return authentic capture time, current cache identity/epoch/sequence, full-snapshot
and trust state, not renew or recreate a session. No existing cache helper is imported.

The frozen validated schema includes dataset manifest/files, optional authoritative
chunk maps(offset,length,SHA256), object state/size/verification time/reported chunks,
worker cache identity/epoch/sequence/observed_at/fresh_until/trust/full-snapshot,
capacity/disk/lookup metadata and explicit eviction records. A chunk report also
binds parent file digest and verification time. Bounds:50datasets,100file paths per
dataset,3inventories,4096objects/inventory,1000chunks/map or object,100eviction events.
Byte/count integers are nonnegative <=2^53-1 for exact JSON; aggregate byte bounds
are validated. Paths are bounded logical metadata, never opened.

- Required bytes count unique immutable content digests, not file aliases. Conflicting
  known sizes/digests invalidate metadata. Shared content is counted once per worker
  for usage, even when multiple datasets reference it. Dataset coverage may overlap
  other datasets, so summing dataset rows is not a unique storage total.
- Inventory is fresh only if authenticated, sequence>0 and observed_at<=at<fresh_until.
  Stale, untrusted, future or absent inventory yields unknown/null, not cache misses.
  An incomplete inventory cannot prove an absent object; explicit complete object
  evidence can still prove a fully covered dataset. Coverage is advisory, never a grant
  to schedule, open, reserve, stage or assume that future reads will hit.
- Whole-file evidence requires matching file digest/size, verified state and a valid
  verification time <=inventory observation. Missing/corrupt/removed/unverified states
  contribute no verified bytes. A verified zero-byte file is distinct from a missing one.
- Partial evidence requires an authoritative manifest chunk map and a report matching
  parent digest, chunk digest, offset/length and verification time. Union half-open
  [start,end) intervals per immutable object. Duplicate/overlapping ranges count once;
  a proven whole file dominates chunk evidence. Reported_bytes/progress alone is never
  used. Invalid or missing chunk metadata keeps the total unknown; any independent
  valid ranges remain a separately labeled proven lower bound.
- An incomplete/missing manifest makes required/cached totals, ratio and local/remote
  estimate null. Known complete metadata:coverage_percent=100*cached/required when
  required>0; zero required bytes yields null percent, with completeness tracked separately.
  Missing zero-byte objects are incomplete; an empty manifest can be complete.
- local_bytes=cached_bytes and remote_required_bytes=required_bytes-cached_bytes are
  **logical demand for one full staging pass**. transfer_savings_estimate_bytes equals
  that pass's reusable application bytes; it is not measured wire traffic or a future
  reuse prediction. Do not sum estimates across overlapping datasets or cache layers.

Worker usage projection includes inventory status/observed_at/cache_id/epoch/sequence,
logical_verified_bytes(unique proven object/range bytes across the inventory), separate
proven_lower_bound_bytes, capacity_bytes, utilization_percent, physical_allocated_bytes
(null), disk_total_bytes/disk_used_bytes, lookup_hits/lookup_misses/hit_ratio_percent,
lookup_scope and over_capacity. Utilization=100*known logical bytes/positive configured
application capacity. Disk used is the entire worker filesystem, not application cache
usage. Logical bytes are not allocated blocks. Stale usage/count ratios stay null;
retained disk metadata carries its old observation and stale status.

Lookup hits/misses are compatible cumulative **application request** counts for one
worker/cache epoch. Ratio=100*hits/(hits+misses) only when both counts are available
and denominator>0. Unknown counts or zero observations ->null ratio. No per-dataset
hit attribution is invented. Evictions have ID/worker/object digest/logical bytes,
observed_at/reason plus application provenance. Only explicit eviction records appear;
CACHE_REMOVED alone is not proof of eviction. Demo events are window-relative fixtures,
not a persistent event log or an action performed by monitoring.

### Linux FS-Cache and NFS boundaries

fscache={layer:linux_fscache,label:Linux FS-Cache,source_id:demo-fscache-v1,
origin:simulated,snapshot_at,scope,schema_profile,workers,note}. Per worker:
status=available|disabled|statistics_unavailable, read_operations_total,
write_operations_total, objects_culled_total, backing_used_bytes, lookup_hits,
lookup_misses, hit_ratio_percent, counter_epoch, observed_at and reason.
The fixture has pi01 available with4200reads/900writes/7culls and90MB separate
backing usage; pi02 disabled; pi03 statistics unavailable. Disabled/unavailable fields
are null, not measured zeros. Lookup counts/ratios are null in **all** these fixtures:
read/write operations do not provide a compatible lookup hit/miss denominator.
This normalized synthetic profile is not a parser or claim of installed kernel support.

nfs={layer:nfs_storage,label:NFS storage,status:separate_view,route:/nfs,note} links
to the existing independent NFS page. Its throughput is not copied into cache savings.
No FS-Cache/app bytes, worker filesystem totals or NFS throughput are added together.
The FS-Cache source semantics are version-dependent; future adapters need an approved
source and tested mapping. Reference:[Linux FS-Cache statistics](https://docs.kernel.org/filesystems/caching/fscache.html).
No kernel procfs file, original registry/database, cache object or Pi was read.

## Phase 5 implemented Jobs & Training / Scheduler Decisions — 2026-11-19

All data is synthetic and explicitly sourced: demo-jobs-v1 / demo-scheduler-v1.
No original job store, log, tensor, checkpoint payload or scheduling function is
read/imported/executed. Live returns503 before either demo adapter is constructed.
Capabilities.phase=5 adds demo-only job_analytics and scheduler_decisions. Existing
cluster/node/cache/NFS/general metric contracts remain unchanged.

### Job routes and authorization

Every job route requires a demo principal. Students see only their bound owner;
admin sees all demo jobs. Counts filter ownership before status/execution/worker
filters. Every subroute resolves owner before projecting data; inaccessible/unknown
job IDs both404. No owner override, arbitrary path/URL, control or mutation endpoint.

| GET path | Parameters in addition to scenario/at | Implemented data |
|---|---|---|
| /jobs | status, execution, worker_id, limit | Authorized summaries, counts and filter coverage |
| /jobs/<id> | None | Job profile, attempts/ranks, latest metrics, checkpoint/recovery metadata |
| /jobs/<id>/history | attempt, rank | Five series for exactly one attempt and optional rank |
| /jobs/<id>/checkpoints | None | Bounded checkpoint metadata timeline |
| /jobs/<id>/events | None | Bounded recovery events and evidence-qualified latency summary |
| /jobs/<id>/logs | attempt, rank, level, limit | Bounded plain-text structured log lines |

Scenarios:standard(default), missing_training_metrics, missing_scheduler_information,
job_source_unavailable, scheduler_source_unavailable. at follows existing timezone-aware
last30days/future5s validation, aligned to5s. status=RUNNING|QUEUED|COMPLETED|FAILED;
execution=single|ddp; worker_id=pi01|pi02|pi03. Worker filter matches latest recorded
allocation, labeled active/historical/not_allocated. limit defaults50 for jobs,
maximum100; logs default100,max200. Unknown/repeated parameters and invalid enums400.
Current fixed catalog is6jobs, with no cursor pagination; limited output sets partial.

Job list data includes schema_version/origin/source_id/snapshot_at/scenario, items,
status_counts(authorized scope before filters), total_visible, filtered_count and
scope=own_jobs|all_demo_jobs. Job summary includes id/name/owner/status/display_phase,
execution/world_size/workers/allocation_state/current_attempt, target_steps/target_epochs,
global_step/completed_epochs/progress_percent, queued_at/observed_at and provenance.
Queued values are null, not fabricated0% progress. Terminal allocations are historical.

Job detail data={schema_version,origin,source_id,scenario,snapshot_at,job}. job extends
summary with attempts(number/world_size/status/start/finish/rank-worker-instrumentation),
latest_metrics, metric_scope_note, synchronization_metrics, checkpoints and recovery.
Job checkpoints/events also have independent authorized routes. No tensor download,
absolute original paths, leases or credentials are returned.

History data includes schema_version/origin/source_id/scenario/snapshot_at/job_id,
attempt/rank/world_size/scope_note and series. Each series follows the shared History
shape with from/to, step_seconds=null(actual timestamped observations), items:[Metric].
Five names:job.training.step(steps), job.training.epoch(completed epochs), job.loss
(dimensionless), job.accuracy(percent), job.training.samples_rate(samples/second).
The fixture defines explicit integral steps per epoch; epoch here means completed
count, not an arbitrary trainer's epoch index. Other workloads require their own mapping.
Attempts default latest; valid numbers1–5 must exist for the job. Rank omitted means
job/coordinator view; rank0–2 must belong to that attempt. No attempt ->400 history,
but detail/log view remains valid. No from/to/resampling or cross-attempt aggregation.

Each Metric includes source, origin=simulated, timestamps, unit/status, quality flags,
window/reset/input IDs and dimensions={job_id,attempt,rank,world_size,aggregation}.
Rank scope entity_id=job:aN:rN; job scope entity_id=job ID. Historical values retain
observation age/stale status. Fractional timestamps are preserved. No interpolation,
null-to-zero conversion or trace generation in the frontend. Detail/history/log calls
share exact snapshot_at, scenario and scope; UI rejects mismatches.

### Throughput, DDP and checkpoint/recovery semantics

TrainingPoint has timestamp/global_step/processed_samples/loss/accuracy. Per-rank
throughput=delta processed_samples / actual elapsed seconds; first/missing/reset/
non-increasing/over300s-gap pairs yield null flags. Zero delta with valid pair is0.
Counters reset per attempt; history never connects the100-step failed attempt to
its80-step checkpoint resume. Throughput counts processed samples, possibly repeated,
not unique dataset samples or network bytes. No step-count multiplier guesses.

DDP job progress/loss/accuracy are labeled coordinator rank0 observations, not global
means/reductions. Global throughput requires all mapped ranks' aligned timestamp pairs
and counters; missing rank ->null with covered_ranks/expected_ranks and quality flags.
Rank0/1 remain inspectable; demo rank2 has no instrumentation. all_reduce_duration,
barrier_wait, gradient_sync_bytes and rank_skew are explicitly unavailable; no rank
timing differences are reinterpreted as synchronization telemetry.

Checkpoint metadata includes ID/job/attempt/global_step/state(candidate|committed),
world_size/acknowledged_ranks, recorded size/time/kind/source and recoverable_group.
A committed DDP group requires exactly all ranks; a2/3 candidate is not recoverable.
Candidate byte size is only recorded candidate metadata, not a completed group estimate.
No filesystem existence/copy is treated as committed metadata or training restoration.

Recovery events distinguish attempt failure/detection, replacement, checkpoint selection,
copy, explicit training-state restoration and resume. Latencies require correctly
ordered event pairs for the relevant attempt. Confirmed resume requires restoration
and resume events; copy alone gives no confirmation. Fault-to-detection remains null:
the fixture has no physical fault timestamp. Standard single-job resume latency100s
and detection-to-restore80s are synthetic recorded intervals, not hardware evidence.

Logs data includes job/attempt/rank/snapshot/scenario/source, items and truncated.
Items bind job+attempt+rank+worker, UTC time, INFO|WARN|ERROR and bounded plain text.
level filters server-side; a UI search filters only returned lines. Tail limit applies
after authorization/scope/level, reports truncation; no streaming/file access. All
nested job schemas are frozen and bounded:50jobs/projection,5attempts/job,3ranks/attempt,
100points/rank,50checkpoints,100recovery events,200log records/job,1000characters/log.
Counters are finite nonnegative safe JSON integers; loss/accuracy validate units/range.

### Recorded scheduler routes (admin only)

GET /admin/scheduler/decisions accepts scenario/at, optional known job_id and limit
(default50,max100). Data includes schema_version/origin/source_id/scenario/snapshot_at,
items, job_ids and filtered_count. GET /admin/scheduler/decisions/<id> returns decision
with matching snapshot fields; unknown ID404. Student403 ADMIN_REQUIRED; anonymous401.
Missing scheduler source503 SCHEDULER_SOURCE_UNAVAILABLE; jobs remain independent.
Job-source failure503 JOB_SOURCE_UNAVAILABLE does not manufacture an empty queue.

Decision: ID/job/attempt/time, requested workers/cores/memory, policy, nullable
candidates/selected_workers/recorded_reasons, trace_status, selected_remote_bytes_estimate,
transfer_estimate_basis, evidence=synthetic_recorded_trace and source/note. Candidates
contain recorded eligibility/resources/CPU, application-cache required/cached bytes,
evidence status, remote estimate and optional recorded reasons. No selector is rerun.
Null selection means not recorded; [] means a recorded selection of no workers.
Null candidate/reason/constraint fields stay not recorded, not inferred from today's
resources, current cache state, selected worker IDs or known policy names.

Candidate remote estimate=recorded required-cached only with verified_snapshot evidence.
Selected estimate sums only a complete known selected group, assuming one full dataset
copy per selected worker (DDP repeated payload included). No selected group/missing
metadata ->null. These are logical application payload estimates, not observed wire
bytes or transfer durations, and never include FS-Cache/NFS totals. decision-102
records504MB under that assumption. Trace statuses/partial envelope disclose omissions.

Protocols: JobMonitoringAdapter.snapshot(requested_at)->tuple[JobRecord,...] and
SchedulerDecisionAdapter.snapshot(requested_at)->tuple[SchedulerDecision,...]. Only demo
implementations exist. A future adapter needs an approved read source, actual capture
identity/times, owner mapping and supported workload metadata. It must not instantiate
legacy job stores/recovery readers that initialize tables, invoke scheduling, replay
reason strings or deserialize PyTorch/pickle payloads. No database migration in Phase5.

## Current Phase7 contract — 2026-11-20

This additive section supersedes earlier proposed export/retention plans for Phase7.
Namespace remains /api/monitoring/v1. capabilities.phase=7; features.experiments/reports
are demo-only. Collectors/live_sources/power_control/live_power_controls remain false.
All JSON previews/mutations use the existing v1 success/error envelope. CSV and JSON
attachments below are explicit download formats, not the general requestJson envelope.
Data routes require a mode-bound synthetic session; live503 before DB/source access.
Student owner is server-derived. Admin can inspect all synthetic owners. No original auth.

| Method / route | Scope and behavior |
|---|---|
| GET /experiments | Owner/admin; origin,cohort,baseline only |
| POST /experiments | Owner; CSRF; one canonical record; immutable creation |
| POST /experiments/import | Owner; CSRF; raw application/json or text/csv, atomic batch |
| GET /experiments/export | Owner/admin; origin,cohort,format(csv/json) |
| GET /reports | Authorized report catalog/formats, PDF unavailable |
| GET /reports/{kind} | Envelope preview; scope below |
| GET /reports/{kind}/export | Same scope, attachment JSON/CSV |

Report kind cluster,nfs,cache,recovery,alerts requires admin; jobs/experiments restrict
students to owned records before counts/calculations/export. Every mutation requires
X-CSRF-Token. Unknown/repeated query parameters400; no paths/URLs/SQL accepted.
Existing GETs remain unchanged. Wrong methods405; unknown reports404; privilege403.

Canonical experiment fields (all required, nullable measurement fields explicitly null):
run_key,name,dataset_id,dataset_version,dataset_bytes,worker_count,cache_condition,
network_conditions,scheduling_strategy,workload,comparison_protocol,recorded_at,origin,
preparation_seconds,transfer_bytes,training_samples_per_second,execution_seconds.
Text nonempty <=200 characters, trimmed, no control characters; run_key1–80 ASCII
letters/digits/underscore/dot/hyphen. worker_count integer1–3; dataset_bytes exact integer
1..2^53-1; transfer_bytes exact integer0..2^53-1 or null. Other metrics finite nonnegative
numbers <=2^53-1 or null; booleans invalid. Total execution includes preparation and
cannot be less than preparation. Throughput unit samples/second, preparation/total seconds,
transfer application payload bytes (not inferred NIC traffic). No metric is auto-derived
from elapsed time or copied from unrelated replays. recorded_at timezone required, year>=2000,
normalized UTC. Dataset version is submitted immutable identity; not independently verified.

Only origin=user_reported accepted on create/import. Its verification is always unverified.
Backend-owned simulated fixtures cannot be uploaded as actual measurements. Strategies exact:
NFS Only, Manual Transfer, Hybrid Cache, Cache-Aware Scheduling. Ownership/id/created_at
are server-assigned; unrecognized fields rejected. Unique(owner,run_key) prevents double
counting repeated imports. Duplicate existing run409 DUPLICATE_RUN with whole batch rollback.
Invalid record400 INVALID_EXPERIMENT; body >64KiB413; import1–100 records, owner<=1000.
JSON strict {"records":[canonical,...]}, duplicate keys/nonfinite numbers rejected.
CSV UTF-8/BOM optional, exact unique canonical header, correct row widths; blank metrics=null.
CSV formula-leading text (=,+,-,@,quote) is prefixed with quote on export; re-import removes
that reversible prefix. It does not evaluate formulas. Templates have null measurement fields.

GET /experiments returns items(server metadata+canonical fields), cohorts,comparison,
strategies,metric_units,record_fields,note. Default origin=simulated; alternative user_reported;
no mixed-origin query. Optional cohort is backend20hex digest of COHORT metadata, never
an authorization token; unknown in current owner/origin404. Query max1000 records; scope
exceeding that400 rather than silently truncating statistics. Admin must narrow if needed.
COHORT=origin,dataset_id,dataset_version,dataset_bytes,worker_count,network_conditions,
workload,comparison_protocol. Same cache condition required within each strategy; different
conditions across strategies are explicit treatments. Baseline defaults NFS Only, enum above.

comparison={valid,reasons,baseline,groups,note}; group={strategy,runs,cache_conditions,metrics,
points}. points are submitted timestamp/run_key/four metrics, sorted time/run key per strategy.
Line chart x is repeated-run index, not elapsed time; nulls split lines. Metric summary contains
unit,direction,n,total_runs,mean,sample_sd,improvement_percent,improvement_unavailable_reason.
Arithmetic mean and sample SD(n-1); SD null for n<2. Percentage improvement for lower-is-better
=(baseline_mean-candidate_mean)/baseline_mean*100; throughput higher-is-better uses inverse
numerator. Negative means regression. Incompatible/absent baseline, incomplete metric
coverage or nonpositive baseline =>null percentage plus reason; numeric overflow is also unavailable. Metadata-valid does not
imply every metric is complete. No significance, error-bar or causation claim is made.

Report preview data includes report_kind,title,watermark,mode,generated_for,generated_at,
snapshot_at,origin,rows,note,comparison(experiments only). Row fields:entity,metric,value,
unit,source_id,origin,status,sample_at,note. Null stays unavailable, never zero-filled.
All demo reports watermark SIMULATED · DEMO REPORT; origin top-level simulated denotes
generation environment, while user_reported input origin remains on each experiment row.
Independent resource/NFS/cache/job/alert replays are never joined as a single incident.
NFS values are per-client-mount5s deltas, not Ethernet throughput or server instrumentation.
Cache application and Linux FS-Cache rows retain separate sources and are never summed.
Recovery physical fault times stay null; alerts are persisted explicit simulation evaluations,
not current cluster health. Alerts counts cover all; latest200 instance rows, explicitly noted.
No recorded alerts yields empty rows, not a healthy claim. jobs retain attempt/rank caveats.

Reports accept snapshot_at (existing demo anchor bounds:past30d, <=now+5s, rounded5s),
origin/cohort/baseline for experiments and format(csv/json) for export. Preview at omitted anchor
uses backend now. JSON download is the report object; CSV repeats watermark,report_kind,
snapshot_at,entity,metric,value,unit,source_id,origin,status,sample_at,note. Empty CSV includes
one no_recorded_data metadata row. Downloads have Content-Disposition, no-store/nosniff and
X-Monitoring-Provenance. Record JSON export is {"records":[canonical,...]}, CSV canonical
fields only, making user-reported records round-trip importable. Simulated exports remain
simulated and cannot be imported as submissions. All exports bounded by authorized query.
Exports regenerate current records; snapshot_at anchors replay only, not immutable DB history.

### Recovered partial Phase6 backend (not COMPLETE_VERIFIED)

Existing admin-only GET /admin/recovery, /admin/alerts/rules, /admin/alerts,
/admin/alerts/history; CSRF POST /admin/recovery/demo-actions, /admin/alerts/demo-evaluate,
/admin/alerts/{id}/acknowledge and PUT /admin/alerts/rules/{id} are registered.
Demo actions exact node_id/action/request_id/expected_mode, with pi01..03, allowlisted
simulate_power_on/off/recovery, expected_mode=demo, idempotent request IDs; no command
transport. Live action403 before auth/DB. Electrical power unknown, independent heartbeat.
Evaluation accepts scenario and steps1..31, server-owned simulation observations only.
Rules use revision,warning,critical,hysteresis,duration_seconds,resolve_seconds,enabled.
Rule updates optimistic409 conflicts, ack active-only/idempotent, missing404; all admin.
The full Phase6 engine contract/UI/tests remain incomplete and require separate assignment.
This section records actual routes, not a Phase6 acceptance claim.

## Phase8 actual node/NFS contract — 2026-11-21

Explicit assignment adds separate /api/monitoring/v1/live/* routes; existing demo
metrics/routes are not reinterpreted as actual data. capabilities.phase8, mode enum
now demo|live|hybrid. live_monitoring denotes the available UI; collectors/live_sources
true only with configured non-demo endpoints, not proof of current reachability.
All power_control/live_power_controls=false. Original APIs/services unchanged.
Demo ignores live config and opens no transport. Live denies old demo data503.
Hybrid demo identities/cookies stay synthetic, authorized actual surface is separate.
JSON envelope mode matches process, data/metric origin=actual for source observations.

| GET route suffix under /live | Authorization / response data |
|---|---|
| /session | Independent configured bearer; role admin/student and permissions |
| /overview | Either live role; fresh aggregate capacities/counts/coverage/poller status only |
| /nodes | Admin; actual items for pi01/pi02/pi03, unconfigured explicitly labeled |
| /nodes/{id} | Admin; known node detail, unknown404 |
| /nfs | Admin; optional node_id, client mounts/catalog status, no server measurements |
| /collectors | Admin; per-node source health/error/retry/age, no endpoint URL/token |
| /history | Admin; node_id,metric,mount_id(for NFS),limit1–360; returns at most120 retained points |

All data methods GET only, mutation405. Demo or missing live-token config503 LIVE_DISABLED;
missing/wrong bearer401 LIVE_AUTH_REQUIRED; student detail403 ADMIN_REQUIRED.
Demo admin cookies/identity headers never authorize actual routes. No bearer in URL/cookie.
Configured independent student aggregate grant does not map to original owners or expose
actual jobs. Old job/cache/report/recovery adapters remain simulated/disabled in live.
No raw source response, current_job, allocation, lease, IP or credentials are passed through.
Unknown/repeated query400. No requests accept source URLs/SQL/paths or trigger polling.

Live node contains id,configured,origin,reachable,electrical_power_state=unknown,
primary_source, status, sources,metrics,per_core,network,nfs,nfs_catalog_status,
collector_heartbeat,note. Sidecar configured =>primary even on failure; no silent
fallback to agent/demo. Source status fresh/stale/unavailable/not_sampled with age_seconds,
last_attempt/last_success Unix seconds, sanitized error, failures,next_poll_in_seconds.
Not configured nodes have status not_configured. Source reachability never proves power.
Collector heartbeat is sampled-status metadata, not a second heartbeat clock.

Metric={name,value,unit,origin:actual,source_id,sample_at Unix seconds,status,
quality_flags,calculation,optional window_seconds}. Missing value null/unavailable;
retained last values stale when source fails/expires. Agent source agent:piXX; sidecar
sidecar:piXX. Rounded agent GiB conversions carry rounded_gib_approximation; legacy
network rates deliberately null/legacy_shared_network_window_unknown. No unsupported
per-core/swap/uptime/NFS value inferred. Sidecar network per interface, no implicit sum;
selected interface required for node.network.* gauges. Subrows share primary freshness.
RAM sidecar used=total-available, legacy psutil.used semantics remain source-labeled.

Overview is actual generated snapshot_at with configured/reachable/primary_fresh_workers,
CPU/RAM unweighted mean of fresh node percentages and covered/configured counts. It is
not a capacity-weighted utilization. All missing mean null, not zero. Poller_running and
polling_enabled are distinct; factory alone never starts polling. History120points/key
in memory, no durable SQLite migration/backfill. Source polling failure appends null gaps.

Sidecar wire endpoint GET /v1/snapshot uses its own distinct bearer, cached only;401/404/
405/503JSON errors; no command/path arguments. Schema1 identity node_id,origin=actual,
source_id,instance_id,boot_id,observed_at wall Unix,monotonic_seconds,heartbeat,
cpu aggregate/per_core/logical_cores/window, memory/swap bytes+percent,temperature_c,
uptime_seconds,local root disk bytes+percent,network NIC exact decimal-string counters
and bit/s rates, nfs array, nfs_catalog_status,component_errors. Max64NICs/1024cores;
backend accepts <=32NFS mounts. Kernel reads <=2MiB/interface, mount catalog<=256 entries.
HTTP4concurrent handlers, per-connection3s timeout. No dependency or installation hook.

NFS rows reuse v1 NfsMount/NfsSample counter keys, decimal-string unsigned64 counters,
actual source timestamps/origin and per-mount/source/namespace/epoch identity. Sampler
uses mountinfo metadata and mountstats1.0/1.1; RPC layout8/9 columns, RPC iostats1.0/1.1.
READ/WRITE payload is server bytes counters4/5; RTT cumulative ms converted to microseconds,
mean delta RTT/delta completed operations. Retransmissions=delta transmissions-delta ops,
ratio=extras/all transmissions (not extras/ops). No NIC throughput substitution.
Elapsed is remote monotonic; caller requested_at never backdates actual captures.
Epoch covers process/boot/namespace/mount/root/device/remount-age regression/RPC cohort.
Scope/reset/decrease/first/gap/missing windows null with flags, zero denominator null.
No live cross-mount totals (shared-superblock aliases may overlap). catalog available
empty is distinct from unavailable. Failed catalog marks retained state unknown; disappearance after a successful catalog
becomes not_observed, not server failure.
io_health=not_probed; server labels/config do not imply which Pi hosts a server.

Configuration file under monitoring-lab only, <=16KiB schema1; source URLs are operator
literal-IP http(s) origins with fixed GET paths, proxies/redirects disabled and verified
TLS for https. Poll interval5–60s, timeout0.1–3s, freshness2interval..300s. Transport
body<=512KiB, bounded read1+absolute deadline (~2timeout worst per GET), no retries;
max3node tasks with separate-source backoff<=60s. Future/old/backwards source captures
fail with clock-quality error. Repeated capture never renews sampled freshness.
Config addresses/secrets never come from request body/query. Details and installation:
[LIVE_MONITORING](LIVE_MONITORING.md). Actual Pi/NFS verification matrix is in STATUS.

## Current Phase9 application contract — 2026-11-21

This is a new, separately namespaced **actual operator-snapshot** projection, not a
change to synthetic Phase4/5 adapter protocols or replay APIs. Default localhost8091,
API version1/envelope/headers unchanged. Capabilities phase=9 adds
features.application_adapters=true and application_sources_configured (boolean configuration
only, not readiness). collect/live_sources flags retain Phase8 network-collector meaning.
Frontend accepts phase9 capabilities; no new application UI or actual report export.

Prefix `/api/monitoring/v1/live/application`. GET/HEAD/OPTIONS only; other methods405.
Before source I/O: demo or disabled profile503 APPLICATION_AUTH_UNAVAILABLE; missing,
invalid or expired separate owner grant401 APPLICATION_AUTH_REQUIRED. Phase8 infrastructure
admin/student, demo sessions and original cookies cannot authorize. Profile load rejects
configured infrastructure token reuse. No global application admin. Every query is exact
owner, including child/artifact reads. Dataset shared-reader ACL integration deferred;
only owned datasets. Cross-owner/unmapped/absent job/dataset404 NOT_FOUND. Owner/path/
URL/SQL parameters not accepted. Invalid/duplicate/unknown query arguments400 BAD_REQUEST.

| GET suffix | Allowed query | data fields |
|---|---|---|
| /session | none | owner (authorized caller only), permissions owned_datasets/owned_jobs, global_admin=false |
| /sources | none | items registry/jobs, generation, snapshot availability/age; no paths, credentials or other-owner counts |
| /datasets | none | status, source, owner_scope, items, hit_counts/miss_counts/hit_ratio availability objects |
| /datasets/{id} | none | Same bounded collection shape with one owned dataset (or stale empty);404 if fresh source has no owned match |
| /jobs | status (one bounded exact recorded status) | status, source, owner_scope, items, truncated; max200 |
| /jobs/{id} | none | status,source,job,attempts,ranks,queue_reason/availability (recorded text only, not scheduler explanation) |
| /jobs/{id}/training | none | status,source,job,training summaries/timings/history/issues/synchronization availability |
| /jobs/{id}/checkpoints | none | status,source,job,checkpoints status/items/truncated |
| /jobs/{id}/recovery | none | status,source,job,events status/items/truncated |
| /jobs/{id}/scheduler | none | status,source,job,decisions/reasons/synchronization_seconds all NOT_INSTRUMENTED |

All data includes origin=actual, observation=operator_snapshot and authorization_scope=
exact_owner. These identify an authorized actual-record source, not successful production
verification; automated fixtures exercise the same wire contract only within tests.
No source failure or hybrid mode substitutes simulated values. Existing demo cache/jobs/
reports stay on their old namespace with simulated origin/watermarks. Only the configured
fixed profile/publication reads are permitted; app factory does not read published data.

Source object: id registry|jobs, generation (opaque<=80), captured_at UTC Unix seconds,
age_seconds, status AVAILABLE|STALE, origin actual, observation operator_snapshot.
Application timestamps (job/event/capture/checkpoint fields) are numeric UTC Unix seconds;
only the common generated_at envelope is RFC3339. Source capture is not the job update,
trainer sample or worker heartbeat time. Defaults max_age_seconds30 (5–300 configurable).

Missing/corrupt/hash-changed/incoherent/schema/ownership-unavailable sources503
APPLICATION_SOURCE_UNAVAILABLE, sanitized static reason code only. /sources reports
per-source UNAVAILABLE independently. Valid stale list sources return200 status=STALE,
items=[] and stale metadata; stale job detail503. No stale private rows served. A registry
fresh capture can contain an expired/disconnected worker; its coverage stays null.

Dataset item: id,version,layer=application_cache,origin,source,status,manifest_sha256
when verified, required_bytes (unique content, not logical path sum), unique_files,
files (owned logical paths/digests/sizes), workers and unavailable chunk_coverage/
eviction_history. Malformed/incomplete manifest/object binding => PARTIAL_RECORD,
required_bytes=null, workers=[], never guessed coverage. Max50datasets;10kentries.
Worker row: worker_id,inventory_status,cached_bytes,required_bytes,coverage_percent,
complete,files. Fresh full trusted whole-file proof only; known uncached0 distinct from
STALE_OR_UNTRUSTED/NOT_REPORTED/REGISTRY_UNAVAILABLE/INVALID_INVENTORY null. Zero byte
objects still require VERIFIED presence for complete=true. Coverage ratio null if total0.
No controller_epoch publication proof means unknown coverage. Chunk map and cache lookup
hit/miss counts are NOT_INSTRUMENTED; no partial-byte extrapolation, FS-Cache/NFS sum,
cache eviction cause, scheduler eligibility or network savings inferred.

Job projection whitelists job_id/status/job_type/node_id and recorded timestamps/retries/
return_code/checkpoint_size_bytes, record_status and missing_fields. No job_config,
storage/checkpoint paths, user error text, IPs, fencing/lease credentials or other owners.
Queue reason (when recorded) is a queue annotation, never a decision trace. Recorded
status does not imply current worker connectivity. Child tables absent=>NOT_INSTRUMENTED,
empty existing table=>AVAILABLE items=[]; max200 with truncated flag. Missing nullable
scalar fields remain null; missing schema fields listed, no default zeros/attempts.

Training summary: profile,rank,world_size,attempt=null,captured_at,
scope=published_final_summary,final_loss,final_mse,training_steps,accuracy_percent,
loop_seconds,program_seconds,samples_per_second. Metric objects use:

```json
{"value":null,"unit":"seconds","status":"NOT_INSTRUMENTED","reason":"No synchronization latency instrumentation."}
```

Available scalar metric status AVAILABLE; present invalid value INVALID_RECORD; missing
null NOT_INSTRUMENTED. Accuracy supported examples fraction→percent. Checkpoint example
MSE remains squared_error, not generic final loss. DDP samples/s only when explicitly
recorded per-rank samples and positive final-loop seconds; method derived, scope
published_rank_final_loop and formula included. No global reduction/synchronization
latency inferred. Timing reports copy supported schema1 seconds fields only; original
report builders never invoked. No summary manufactured into history.

History status AVAILABLE only for supported published single-file rank epoch samples;
series separated per artifact/rank, points epoch,total_epochs,loss,accuracy_percent,
sampled_at=null,global_step=null, attempt=null. timestamp_status/attempt_status both
NOT_INSTRUMENTED; no files or attempts joined, resets/mixed ranks reject. Max1000points.
Missing/incompatible/stale/hash-failed artifact becomes an issue with index/status/reason
(no path), training status PARTIAL_RECORD. Max16artifacts/job,1MiB each; no raw logs or
predictions/config returned. /training confirms owned job before filtering/opening artifacts.

Checkpoint journal items: publication_id,retry_count,attempt_id,worker_id,kind,size_bytes,
phase,global_step,completed,created_at,updated_at,recorded_committed,trainer_restored=null.
Recorded COMMITTED is publication only; no checkpoint payload/head repair/pickle read.
Legacy path/size fields alone do not fabricate committed records. Recovery items safe
id,kind,worker_id,observed_at,origin only; details_json excluded even for the owner.
No electrical power/fault/resume confirmation inferred from labels or checkpoint copy.
Scheduler unavailable because inspected diagnostics lack durable owner/job/time identity;
allocations/queue annotations never become reconstructed reasons.

Full operator publication/profile schemas, limits, supported artifact profiles, coherence
and future instrumentation are in [LIVE_APPLICATION_DATA](LIVE_APPLICATION_DATA.md).
No original files/schemas/auth/instrumentation/integration modified; monitoring SQLitev3
unchanged. Authorized private real-data verification NOT RUN (no sources/grants supplied).


## Current Phase10 hardening — 2026-11-29

Additive v1 capabilities.phase=10; features.alert_ui,recovery_ui,persistent_live_history,
integration_enabled=false. Existing implemented backend flags remain independent of page
readiness; full feature table in LIMITATIONS. No new endpoint or original API changed.

Raw HTTP Host must be localhost/127.0.0.1/::1 or configured loopback bind (optional valid
port). Reject userinfo/path/query/fragment/public/malformed host400 BAD_REQUEST, same
JSON envelope; do not trust X-Forwarded-Host. Non-ASCII CSRF now403rather than500;
private bearer config requires32–256visible ASCII characters. Hidden dot/source paths
404. CSP frame-ancestors none/no wildcard credentialed CORS unchanged. Sidecar CLI
requires explicit unicast bind, wildcard/multicast refused before any sample/listener.

Observation-only GETs of recovery/alerts/experiments/reports/exports now use query_only
transactions without a RESERVED write lock; no projection/schema/mutation contract change.
Live runtime skips thread executor if all sources before next_poll; same3node concurrency,
interval/deadline/backoff/history gaps. No API read starts source polling.

Successful bounded synthetic /metrics/history and /admin/nfs/history payloads >=64KiB
may return Content-Encoding:gzip when accepted. Vary:Accept-Encoding, gzip;q=0 honored;
decoded envelope/units/quality/lineage/reset gaps unchanged. Browsers decode transparently;
non-browser clients must honor Content-Encoding. Auth/private/actual snapshot responses
not compressed. Chart tables mount only when expanded, complete accessible data retained.
No API prefix routing/feature-flag switch/auth bridge/iframe/actual report added.


## Resumed Phase6 complete contract — 2026-11-29

This explicitly supersedes the historical partial Phase6 appendix and Phase10 false UI flags.
No API version or endpoint/schema change. Capabilities highest phase stays10;
features.recovery_ui/alert_ui=true, demo_recovery_actions/alerts true only in demo;
power_control/live_power_controls=false in every mode. UI availability never grants real
control permission. /recovery and /power share the functional demo workspace; /alerts new.

All operations routes require demo-admin; demo student403, anonymous401, live/hybrid read/
alert mutations503 before DB, recovery actions403 before auth/DB. All writes require CSRF,
unknown/duplicate query400, invalid body/scenario/fields400. No actual source or token can
turn these routes into a power transport. Responses preserve v1/origin=simulated/schema1.
Live/hybrid UI displays disabled controls and no simulated data fetch or substitution.

GET /admin/recovery adds controls.actions=[simulate_power_on,simulate_power_off,
simulate_recovery], limits={events:100,attempts:50}, counts={events,attempts}. Counts cover
persisted monitoring-local rows; events/migrations/attempts are bounded latest projections.
Clock={simulated_at:UTC Unix seconds|null,steps:int}. Seed observed_at=0 means no timestamp
observed, not fresh heartbeat. Node connectivity,agent_health,demo esp32_status,simulated
power and electrical state unknown remain separate. Actual ESP32 uninstrumented.

POST /admin/recovery/demo-actions exact body node_id,action,request_id,expected_mode=demo.
Allowlisted request ID8–80characters idempotent across restart; same ID/different action
409 CONFLICT. No real command sent; response external_command_sent=false and electrical
unknown. Power action changes only its simulated power card, not heartbeat/connectivity.
Recovery records selected/copied/restored/migrated separately, monitoring-only fake job.
Frontend uncertain recovery retries preserve same request ID; clearing retry is not undo.

GET /admin/alerts/rules adds scenarios (server catalog), step_seconds=10,max_steps=31,
entities=[pi01,pi02,pi03,pi03-inputs,collector-demo],clock. Eight existing rules unchanged.
Scenarios baseline,healthy,warning,critical,worker_offline,nfs_unavailable,collector_failure,
cache_warning,missing,stale. POST /admin/alerts/demo-evaluate exact scenario,steps1–31,
advances only explicit simulation time. Repeating an evaluation intentionally advances
another window; an uncertain result requires refresh before deciding to evaluate again.
There is no automatic evaluator or live alert collection.

Rules edit complete revision,warning,critical,hysteresis,duration_seconds,resolve_seconds,
enabled. Numeric0<warning<critical<=100 (temperature<=120), hysteresis>=0 below warning
and threshold gap, durations0–3600integerseconds, revisionpositiveint/enabledboolean.
Boolean warning/critical/hysteresis fixed1/1/0; durations/enabled configurable. Optimistic
409 rule conflict; reload current revision before saving. Change explicitly resolves prior
instances as configuration_changed/configuration_superseded, not condition health recovery.

GET /admin/alerts optional status active|resolved,severity warning|critical,rule_id known,
entity_id known,acknowledgment acknowledged|unacknowledged,limit1–200(default100).
Counts active/resolved/unacknowledged global admin scope; filtered_count before limit.
Items contain rule/source/entity/units/severity/status,quality of last simulation sample,
values/timestamps/ack fields. Missing latest value null, stale/missing quality distinct;
resolved quality historical. Pending transitions show valid-duration progress, not timers.

GET /admin/alerts/history optional alert_id,kind,limit1–200(default100); known kinds opened,
escalated,downgraded,resolved,acknowledged,configuration_superseded. Independent of instance
filters. History/lifecycle inbox local-only; no external notifications or browser permissions.
POST /admin/alerts/{id}/acknowledge exact empty object{}, idempotent active acknowledgment;
missing404,resolved409. Ack does not resolve; critical escalation resets acknowledgment.

Duration requires consecutive valid observations; duplicate/older samples ignored, missing/
stale/epoch/large gap breaks pending time, never resolves active state. Hysteresis holds
current level until threshold clearance and configured duration. One active alert per
rule/source/entity/origin persisted; all revisions,ack/history survive monitoring restart.
No original schema/instrumentation/control source touched. Exact tests:phase-06 handover.

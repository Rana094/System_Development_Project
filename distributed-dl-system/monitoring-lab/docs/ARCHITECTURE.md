# Proposed monitoring architecture

Status:Phase10 COMPLETE_VERIFIED (scoped hardening/review acceptance) (2026-11-29, Asia/Dhaka); Phases0–5/7/8/9 verified for their
scoped acceptance. Resumed Phase6 is COMPLETE_VERIFIED; only /checkpoints and /settings remain placeholders.
Actual Pi/private application checks remain limited as recorded in LIMITATIONS/TEST_RESULTS.
Dated older sections are historical proposals; latest Phase8/9/10 sections are authoritative.
No original website/service/DB integration or Pi deployment.

## Phase 2 demo dashboard implementation

The user's revised Phase 2 assignment adds functional Cluster Overview and Pi Node
Inspector to the Phase 1 shell. Phase 3 also implements /nfs; six other feature
routes remain placeholders; Phase 4 also implements /cache.
`demo.py` supplies pure time-indexed deterministic data; no random frontend values,
network collector, subprocess, original file import or metrics DB migration.
The v1 overview/nodes/latest/history routes share backend snapshot_at across chart
requests. Explicit replay: pi01 fresh, pi02 stale 90s/missing thermal, pi03 offline.
Only fresh coverage contributes to summaries; histories preserve null gaps.

Demo session bootstrap defaults to a synthetic student; explicit CSRF-protected
identity switch can select demo-admin or demo-peer. Data counts/rows/events filter
server-side by owner. Privileged inspector arrays are withheld from students, and
live mode denies every data route. This is not real credential/owner integration.
Private per-DB session key files and mode-bound cookies remain monitoring-owned.
SQLite schema stays v1; replay history is served on demand, not persisted.

Frontend dashboard modules provide shared metric cards, unit formatters, SVG line
charts with split paths, native hover tooltips, keyboard sample sliders/data tables,
URL-backed selection/tabs/ranges, loading/error/retry and optional 15-second refresh
while visible. Aborted/stale requests do not overwrite new selections; role changes
remount and clear prior data. No new package dependency was added.

## Implemented foundation

React/TypeScript/Vite shell with BrowserRouter, green/off-white branding, white
rounded cards, collapsible desktop sidebar, hidden/expandable mobile navigation,
API-driven mode indicator, loading/error/retry and ten honest placeholders.
Flask factory and Waitress serve built assets and two public namespaced endpoints:
health/capabilities. Only local monitoring SQLite migration v1 is installed:
schema_migrations(version/checksum/applied_at) and app_metadata(key/value, mode).
Mode-specific DBs and resolved project-contained paths prevent cross-mode or
original DB reuse; unknown version/checksum/schema fails without repair.
Default launch/build/stop scripts run independently on 127.0.0.1:8091. Live mode
configuration does not construct any collector. Startup and process lifecycle
were tested, including safe occupied-port failure and immediate restart.

## Purpose and boundaries

An independent monitoring application for the laptop controller and pi01/pi02/pi03.
It observes resources, jobs/recovery, cache/NFS and optional remote-recovery records.
It owns no training, scheduling, storage publication, relay or recovery authority.
The existing website, database schemas, service configuration and Pis remain unchanged.

Application origin is `http://127.0.0.1:8091`. Flask serves built React + TypeScript
assets and `/api/monitoring/v1/*` from this single origin. Debug/reloader and public
binding are off by default. A future development build tool may use a separately
documented loopback port; the standalone demonstration entrypoint stays on 8091.

```mermaid
flowchart TB
    Browser[Browser: React + TypeScript] --> API[Flask monitoring API :8091]
    API --> Auth[Monitoring session and owner/role policy]
    API --> Views[Authorized projections and bounded queries]
    Views --> DB[(Monitoring-owned SQLite)]
    Config[Local operator configuration: demo default] --> Engine[Collection coordinator]
    Engine --> Demo[Deterministic simulated source]
    Engine --> Live[Explicit live adapters]
    Live --> Worker[Allowlisted worker health/resources GET]
    Live --> Records[Approved existing projections or consistent snapshots]
    Demo --> Normalize[Validate, normalize, attach provenance]
    Live --> Normalize
    Normalize --> DB
```

The diagram's live edges are future work, disabled in demo. There is no path from
the browser to arbitrary worker URLs, original SQL, control APIs or MQTT publishing.

## Proposed project organization

Implemented paths and future additions are distinguished below:

| Path under monitoring-lab | Responsibility |
|---|---|
| `frontend/` | Implemented shell, API client, routes, feedback, demo sessions, cluster/node/NFS dashboards, shared charts and tests |
| `backend/monitoring/` | Implemented factory/config/envelopes, demo auth/projections, NFS schema/interface/deltas/replay/APIs |
| `backend/monitoring/collectors/` | Scheduling, deadlines, independent source failures, backoff and shutdown |
| `backend/monitoring/adapters/` | Demo, worker resource, approved job snapshot, cache/NFS and recovery readers |
| `backend/monitoring/database.py` | Implemented monitoring v1/v2/v3 transactional initialization/validation |
| `tests/` | Implemented isolated APIs/auth/database/routing/start-stop/counter/scenario tests |
| `var/` | Monitoring SQLite, secrets, test fixtures, logs and browser evidence; excluded from version control |
| `scripts/service.py`, `start_demo.sh`, `stop_monitoring.sh` | Implemented owned Linux background process lifecycle |
| `docs/` | Durable design, contracts, status, decisions and phase reports |

Dependencies, virtual environments, build output and lockfiles stay inside this
project. No shared `sys.path`, source imports, databases, frontend bundles or
session secrets with the parent application. SQLite belongs on local disk.

## Mode behavior

**Demo (default target across future phases):** deterministic synthetic scenarios for three workers,
single/DDP jobs, checkpoint/recovery, cache warm/cold, NFS unavailable and ESP32
observations. No network, existing filesystem reads, MQTT, PyTorch or live adapter
construction. All samples are explicitly `origin:simulated`; derived demo series
remain simulated. Named demo student identities have separate synthetic ownership;
an explicit demo admin identity can inspect synthetic global views. Demo identities
can never authenticate in live mode. No automatic admin login.

**Live (explicit startup configuration):** allowlisted adapters enabled one by one.
Read-only resource GETs can provide measured metrics; job/cache/recovery observations
may be recorded snapshots until a safe fresh source is demonstrated. Source outage
produces errors/staleness, never demo substitution. Missing optional sources remain
unavailable while healthy sources continue. Demo/live stores and browser sessions
are separated; a mode change requires restart and invalidates mode-bound sessions.
No browser endpoint switches the process into live mode.

An unavailable source is different from a zero-valued measurement. An unreachable
worker is not proof it is powered off; a mount is not proof I/O works; a pulse
receipt is not proof physical recovery occurred. Persist these distinctions.

## Collectors and adapter interfaces

Proposed adapter result: validated observations, source identifier, source/schema
version, source timestamp (nullable), collection timestamp and typed source status.
Coordinator applies timeout/size/sample limits, drops overlapping polls, isolates
failures, and writes batches transactionally to its own SQLite. It never calls
original service initialization, scheduler selection or cache reconciliation.

- Worker adapter allowlist initially contains only GET `/health` and `/resources`.
  Discard sensitive `current_job`, allocation/lease tokens and internal IP data
  before persistence unless a documented admin-only need exists. Resource GB fields
  are rounded GiB; network rates have a caller-dependent window.
- Jobs/recovery adapter reads safe existing projections or an already consistent
  snapshot supplied under monitoring-owned storage. Read only approved tables and
  columns; deny unknown schema versions and preserve raw state versus display phase.
- Cache/NFS adapter reads existing registry/admin observations; never calls inventory
  POST, starts registry ownership, renews freshness, opens NFS payloads, or probes
  transfers. Historical observations remain historical and can become stale.
- ESP32 adapter later reads existing authorized telemetry/history only. No direct
  broker connection, subscription, command generation or wake/pulse endpoint is
  needed for this roadmap. Preserve original `mode` and `simulated` fields per signal.

Existing portal session authentication is not reusable implicitly across origins.
If a future read source requires existing credentials, its access mechanism must
be explicitly provisioned and reviewed without writing original account/session
storage or adding an original endpoint. Until then the adapter stays disabled.

## SQLite and the strict original read-only guarantee

Monitoring migrations apply only to monitoring-owned files. Proposed entities:
`sources`, `collection_runs`, `metric_samples`, `job_observations`,
`event_observations`, plus monitoring users/roles and local audit records.
Samples carry origin, derivation, timestamps, source, entity, owner visibility,
status, unit and optional window/reset identity. Index by source/entity/time and
mode/owner for bounded history queries. Raw original rows, paths and secrets are
not a public API or general data lake.

Initial retention proposal: 7 days raw resource samples and 30 days job/event
observations in monitoring storage; daily local pruning and downsampling can be
added in Phase 7. Pruning must never reach original directories. Preserve cumulative
counter resets and avoid counting duplicate events/overlapping windows twice.

Do not assume `mode=ro` alone ensures zero filesystem writes: SQLite may interact
with WAL/SHM. Default DB-based live adapters stay disabled. Prefer an externally
produced consistent snapshot placed inside monitoring-lab, read with immutable
semantics only while that file is truly stable, and timestamped with the snapshot's
capture time. Never copy just a running WAL database's main file. A future direct
read path requires proof against disposable WAL fixtures with original-directory
writes denied and before/after hashes including sidecars. No original PRAGMA
journal changes, checkpoints, backup creation beside the source, migration, schema
repair or locks from legacy helper APIs. If these guarantees cannot hold, report
the source unavailable. Phase 0 neither opens nor copies any existing database.

## Authorization and information flow

Own Flask signed session, own keys/accounts, HttpOnly/SameSite Strict cookie,
mode-bound identity and CSRF on local authentication mutations. Secure cookies and
TLS must precede any separately authorized external exposure; loopback is permanent
default. Avoid localStorage tokens and wildcard credentialed CORS.

Server-enforced roles:

- Student: owned job summaries, events, checkpoint metadata and history; approved
  node capacity aggregate only. Owner is derived from trusted identity mapping,
  never query/body claims. Filter in storage queries before counts/pagination.
- Admin: infrastructure, global queue/job state, cache/NFS and recovery diagnostics.
  Admin rights are explicit monitoring grants, never inferred from a login name.
- Unauthenticated: service liveness, safe mode/capabilities, session bootstrap only.
  Demo sign-in uses synthetic identities; live sign-in uses independent configured
  credentials and a trusted mapping to existing owners. Missing mapping fails closed.

Do not read/copy original `users.json`, `admins.json`, `session.key` into this app.
Detailed source errors, job names/IDs, cache digests, paths and rank assignments
remain admin/owner restricted. Cross-owner job access returns 404. Metric labels,
aggregate counts, history cursors, exports and error bodies enforce the same policy.

## Reliability, presentation and future integration

The frontend consumes normalized monitoring APIs only. It visibly labels demo/live,
source, sampled-at time, freshness and unavailable values. Chart series with distinct
origins/sources do not merge silently. Source availability and monitoring service
liveness are separate. Use UTC RFC3339 timestamps internally and local display
with timezone; monotonic clocks for local polling/durations.

Proposed resource polling: 5 seconds, 2-second connect/3-second read bounds, one
outstanding call per source, at most three worker calls concurrently; backoff up to
60 seconds. Refine with measured overhead before live acceptance. Observation
reads cannot contend indefinitely with scheduling. Other intervals are in the catalog.

No service unit, reverse proxy, shared cookie, iframe, original navigation link,
database migration or deployment is part of Phase 0. Namespaced APIs and adapters
permit later integration under a separate explicit task; completing Phases 1–10
does not itself authorize it. The laptop remains a single point of failure.

## Phase 3 NFS implementation — 2026-11-19

Only the /nfs placeholder is replaced. The React nfs/ module consumes admin-only
/admin/nfs, /admin/nfs/history and /admin/nfs/schema under the existing namespace.
It reuses metric cards/charts/feedback/session components. URL-backed scenario,
worker/mount/status/range filters feed one snapshot and matching bounded history.
The page shows client health, mounted filesystem table, interactive topology,
six charts and worker comparison. Server topology metadata is always marked not
measured. Role changes remount data views; student sessions issue no NFS data calls.

Backend modules separate validated contract (nfs_schema.py), pure delta/aggregation
(nfs_counters.py), deterministic replay (nfs_demo.py), projection (nfs_views.py) and
authorization/query boundary (nfs_api.py). There is no database migration, stored
telemetry, external I/O, background coordinator or new package dependency.

```mermaid
flowchart LR
    UI[Admin NFS page] --> API[Bounded namespaced NFS GETs]
    API --> Policy[Demo principal / admin policy]
    Policy --> Views[NFS snapshot/history projection]
    Views --> Demo[Deterministic DemoNfsCollector]
    Demo --> Schema[Client mount cumulative NfsSample]
    Schema --> Delta[Reset-aware deltas / actual elapsed time]
    Delta --> Aggregate[Covered sums / weighted RTT and retry fraction]
    Aggregate --> UI
```

NfsCollector is a structural sample(requested_at) protocol. Only DemoNfsCollector
implements it; live mode fails before instantiation. A future adapter must supply
actual capture timestamps and stable mount/source/namespace/epoch identities, with
nullable cumulative payload/RPC counters. It needs an explicitly reviewed safe read
source and parser support before live use; the interface does not authorize a probe.

READ/WRITE refer to NFS payload, never NIC traffic or application syscall bytes.
Normalized unsigned64 counters use decimal-string JSON to preserve exactness.
Rates divide counter deltas by measured elapsed seconds; missing/reset/gap windows
remain null. Weighted RTT and retry fractions use summed counter numerators and
denominators with per-metric coverage; duplicate/mixed-scope windows cannot aggregate.
Each lineage ID includes mount, scenario-specific epoch and full window timestamps.
No frontend counter math, randomness, interpolation or missing-to-zero substitution.

The NFS replay is independent of Phase 2's resource replay: healthy NFS fixtures
include all3 clients even though the cluster fixture has stale/offline resources.
The page explicitly discloses this distinction. Three read-only input mounts and
one synthetic writable scratch export exercise write rates without claiming a
change to the inspected input-only deployment. Scenarios are healthy, slow_server,
retransmission_spike, unavailable_mount, missing_rpc and counter_reset. Outage/reset
transitions are relative to the requested history end, not persistent incident logs.
See API_CONTRACT and METRICS_CATALOG for fields, formulas, bounds and quality rules.

## Phase 4 Cache Explorer implementation — 2026-11-19

The explicit user assignment replaces the planned live worker-resource Phase4 with
**demo Cache Explorer**. Live-resource adapters remain unimplemented and require a
separate assignment; this phase does not move live enablement into another phase.
The /cache page and /cache/datasets/:dataset route provide two modules: Application
Dataset Cache and Linux FS-Cache Statistics. Six other shell routes remain placeholders.

Backend cache_schema.py defines immutable bounded dataset/file/chunk/inventory/event
records and CacheRegistryAdapter.snapshot(requested_at). cache_coverage.py performs
pure evidence validation, interval union, content deduplication, coverage and stated
logical-demand estimates. cache_demo.py implements the only adapter plus a separate
FS-Cache fixture; cache_views.py projects layers independently; cache_api.py enforces
admin/mode/query bounds. No original imports, source reads, package dependencies,
background coordinator, migration or telemetry persistence are added.

Dataset coverage uses unique immutable objects. Only fresh trusted inventory can
prove presence/absence. Partial bytes require matching authoritative chunk manifest
metadata and verified offset/length/digest reports. Missing authority yields null
coverage; valid partial evidence remains a separately labeled lower bound. Whole-file
proof dominates chunks; overlapping ranges and shared datasets never duplicate logical
worker usage. Filesystem usage and physical allocation are distinct from logical cache.

The frontend cache/ module requests one backend snapshot and a matching dataset detail,
reusing session/feedback/state badges. It implements searchable dataset list/locality
matrix, deep worker evidence links, distribution bars, worker storage, available lookup
counts/ratios, eviction history and manual refresh. Native meter bars avoid inline styles
under the existing CSP. Backend numbers are used directly; no client-generated coverage.

FS-Cache fixtures use their own source/layer/status/epoch; cache read/write/cull counters
are not app hits/misses/evictions. NFS remains a separate view. Cross-layer byte/savings
totals are explicitly null. Estimates assume one full reuse of one selected dataset and
never claim measured network savings. Registry failure leaves FS-Cache independently
visible, with no false zero-capacity or zero-coverage conclusion.

Scenarios:distribution(502MB=500MB+2MB, pi01full/pi02500MB/pi03empty), verified_chunks
(version2 single502MB object, pi02 verified500MB chunk), missing_metadata, eviction,
registry_unavailable and stale_inventory. Additional datasets show8MB chunk overlap,
shared-content aliases and unknown legacy metadata. These are independent synthetic
fixtures, not existing cache features or actual worker health. Schema/API details and
future live evidence gates are in API_CONTRACT; actual source findings are in PROJECT_CONTEXT.

## Phase 5 Jobs & Training / Scheduler Decisions — 2026-11-19

The explicit Phase5 assignment implements demo /jobs, /jobs/:jobId and /scheduler.
Four other top-level feature routes remain placeholders. Backend job_schema.py defines
frozen job/attempt/rank/point/checkpoint/recovery/log/decision contracts and both adapter
protocols. job_demo.py supplies the only implementations; job_views.py normalizes metrics,
throughput, evidence and owner-safe projections; job_api.py enforces bounds/authorization.
No live source, original import, selector execution, database migration or new dependency.

Students see only their jobs and all related subresources; admin sees all synthetic jobs.
Scheduler candidate resources/cache/global history are admin-only. Phase2's four shallow
job IDs/owners/statuses remain unchanged; the analytics replay adds terminal examples
and detail. Resource/cache replay state is explicitly independent of training/decision
fixtures, not current health evidence or an instruction to run jobs.

The frontend analytics/ module reuses shared cards/SVG charts/feedback/session policy,
adds attempt/rank controls, fixed-scope history, checkpoint/recovery timelines and bounded
logs. URLs preserve filters/scope; requests share the backend snapshot. DDP mapping is
explicit, rank2 is uninstrumented, coordinator metrics are labeled and group throughput
requires all aligned rank counters. Throughput/epoch calculations occur in Python only;
missing values remain gaps. Synchronization metrics are never inferred.

Scheduler list/detail requests show recorded synthetic traces, optional candidates,
constraints/locality/selection/reasons, and explicit missing states. Estimates use the
recorded application cache snapshot, not Phase4's current fixture or a fresh selector.
Checkpoints/restore events preserve candidate/committed/copied/restored distinctions;
training-state acknowledgment is needed for a confirmed resume. Fault time remains unknown.
See API_CONTRACT/METRICS_CATALOG for bounds/units/derivations and future read-source gates.

## Phase 7 Experiments and Reports — 2026-11-20

Explicit assignment replaces planned retention work. No pruning or background collector.
New experiment_schema.py defines SQLite v3; experiments.py validates canonical immutable
records, imports, fixed fixtures and comparison calculations; experiment_api.py enforces
owner/CSRF/mode/query bounds. reports.py reuses pure demo views and monitoring-owned
alert/recovery records. It never reads original modules, databases or external sources.
Existing v1/v2 migration checksums remain unchanged, upgrades are transactional and mode
isolated; twelve fixed simulated experiment runs seed only demo. Record counts bounded.

The frontend research/ module adds /experiments and /reports without changing existing
routes. Shared filters/download links/request lifecycle and comparison SVG charts remain
independent of earlier charts' hardcoded simulated labels. Nulls are gaps, units explicit;
accessible record/statistic tables expose chart numbers. Forms/imports persist only own
unverified user_reported records. Switching synthetic identity remounts and clears data.
Submitted records remain user_reported in API/storage/charts/exports even within demo mode.
Reports always carry SIMULATED · DEMO REPORT; user input origin is preserved per row.

Comparisons group records by explicit immutable dataset identity/size, workload, protocol,
worker count, network conditions and origin. Strategy/cache treatment may vary between
strategies; multiple cache conditions within one strategy invalidate pooling. Full metric
coverage and positive baseline required for percentage claims. Means/SD/counts are descriptive,
not significance or proof of causation. Imports never become verified experimental evidence.

Reports are bounded point-in-time projections, not persisted historical report objects.
Replay snapshot_at fixes the synthetic metric anchor; export regenerates current experiment/
alert records. Persist generated_at separately. No automatic aggregation across independent
replays, cache layers, DDP attempts/ranks or unknown metrics. All infrastructure reports
are admin-only; students export owned jobs/experiments. JSON and CSV downloads same policy.
Optional PDF omitted; no dependency added. Live routes fail before source/DB access.

Phase6 partial backend remains registered with local-only simulated actions and alerts.
No Phase6 recovery/alert UI or full acceptance was completed; see phase-06 handover.
Phase7 tests verify schema preservation, report reads and live403 only, not the entire engine.

Phase7 final acceptance2026-11-21:141Python+98frontend tests PASS, production build73modules,
real HTTP startup and desktop/mobile browser checks PASS. Source isolation audit PASS.

## Phase8 live node/NFS implementation — 2026-11-21

Explicit Phase8 replaces the planned ESP32 scope. live_config validates operator source
origins/secrets/bounds; live_transport performs fixed-path proxyless/no-redirect bounded
GETs; live_adapters normalizes legacy/sidecar observations, strips private fields and
implements LiveNfsCollector. live_runtime owns explicit background polling, failure
isolation/backoff, selected primary source and120point/key memory histories. No SQLite
schema change. Factory is inert; __main__/start_monitoring.sh explicitly starts/closes
runtime. API readers never poll; sources stale independently, missing !=zero, no fallback.

Optional sidecar/LinuxSampler is standalone stdlib, read-only proc/sysfs/local-root only,
never NFS payload. Sidecar HTTP serves cached authenticated samples,4handler bound, no
command endpoints. Packaging/foreground launch/unit template are manual deployment
artifacts, not permission to install. No Pi deployment/agent/NFS/job change occurred.

Independent bearer roles authorize actual /live API and frontend workspace. Student
aggregate only, admin detailed nodes/NIC/mount/history. Synthetic identities cannot
enter live. Hybrid keeps existing simulation pages separate from /live actual sources,
with mode-bound own SQLite/session. Live has no demo substitution; other features remain
unimplemented rather than invent real jobs/recovery/cache data. Frontend token memory
only, source/time/quality/coverage labels and gaps, actual charts without simulated labels.

Per-mount NFS counters/epochs and monotonic deltas preserve previous v1 semantics while
new wire/API namespace documents actual capture. Server roles discovered from metadata
only. No NIC traffic called NFS throughput, no bind/shared-superblock totals. Full behavior,
source limits and manual installation in LIVE_MONITORING.md. Phase6 remains incomplete.


## Phase9 live application adapter boundary — 2026-11-21

Explicit assignment replaces generic hardening (ADR-051–056). New application/config.py
loads operator-only settings; sources.py validates a bounded atomic publication and
hash-bound sealed local SQLite bytes. Query-only in-memory deserialization never opens
an original or snapshot DB path through SQLite; temp_store MEMORY avoids query temp files.
Only whitelisted ordinary tables/SELECT/functions are allowed; no original module imports.
cache.py validates immutable manifest/SQL/object/session/worker/epoch whole-file proof;
jobs.py projects exact-owner status/attempt/rank/checkpoint/recovery records; artifacts.py
parses whitelisted owner/job-bound JSON/final summaries/timing or strict per-file epoch logs.
application_api.py supplies GET-only /live/application; app factory remains source-inert.

Actual projection shapes deliberately differ from the older fully synthetic analytics
contracts: source schemas lack many mandatory demo fields. They use a separate namespace
and availability statuses, preserving old CacheRegistryAdapter/JobMonitoringAdapter/
SchedulerDecisionAdapter protocols and demo outputs unchanged. No fabricated conversion
into mandatory replay histories/reasons. JobApplicationAdapter and DatasetCacheAdapter
are actual-record snapshot readers; scheduler projection explicitly reports no recorded
history. No new application UI/collectors/report integration or monitoring schema migration.

Separate owner grants are explicit trusted-operator authorization, expiring on every
request; infrastructure admin/student roles cannot cross into private data. No owner
mapping from query/identity/demo cookie or automatic live profile. Default disabled if
real auth unavailable. Tokens not returned/logged; profile/grants excluded from repr.
Exact owner filters precede every child/artifact read; cross-owner job/dataset404.
Raw config/errors/paths/details_json/lease tokens/predictions/pickle and global scheduler
traces withheld. Shared-reader ACLs not integrated; owner-only is conservative.

Every GET sees a newly read publication; no polling/background source thread or source
writes. Snapshot capture freshness and recorded job timestamps/worker inventory freshness
are separate. Stale rows withheld; metadata explicit. Cache disconnection invalidates
coverage without rewriting job status or proving power. Summary != history; checkpoint
commit != restore; per-rank final-loop throughput != global aligned rate. No FS-Cache/NFS
layer sums. All actual source verification without provided authorized data remains NOT RUN.


## Phase10 final hardening and readiness — 2026-11-29

No new original integration or feature UI. Raw Host restricted to localhost/loopback/
configured bind; forwarded host ignored, IPv6 parsing explicit. Non-ASCII CSRF rejects403,
bearers require visible ASCII; optional sidecar CLI wildcard/multicast binds rejected.
Observation GET transactions use deferred BEGIN/query_only, mutations retain BEGIN IMMEDIATE;
existing monitoring schema3/checksums unchanged. Poller skips executor creation when no
source is due, preserving per-source backoff/interval/history semantics.

Bounded synthetic history supports negotiated gzip >=64KiB, with Vary/quality negotiation;
private/auth/actual snapshot responses untouched. Collapsed chart tables lazy-render rows
on disclosure while preserving samples/gaps/native keyboard/tooltips/accessibility.
No persistent live history, downsampling or automatic retention added. New backup helper
creates a fresh0600 recognized monitoring-only DB snapshot; no original source export,
restore/overwrite/pruning. Measurement script owns only loopback fixture processes/DBs
and local sampler. Pi overhead and private production verification NOT RUN.

Read INTEGRATION_GUIDE, DEPLOYMENT, TEST_RESULTS and LIMITATIONS. Prefix mount, sidebar,
frame ancestors, SSO/owner grants, TLS/proxy and host-side flag are future integration
work, not installed behavior. integration_enabled/alert_ui/recovery_ui/persistent_live_history
capabilities false. Phase10 acceptance does not complete missing Phase6 UI.


## Resumed Phase6 completion — 2026-11-29

The explicit new assignment completes the interrupted phase after Phase10. React operations/
contains RecoveryPage shared by /recovery and /power, AlertsPage at new /alerts, RuleEditor,
typed contracts, request/mutation hooks and scoped responsive CSS. Existing hooks/session/
feedback/UI shell reused; no new dependency. Demo student cannot read global operations;
role switch remounts/aborts data. Mode guards render disabled live/hybrid controls and make
no simulated operations calls there. Actual electrical power/ESP32 remain unavailable.

Backend existing operations APIs now add server-owned scenario/action catalogs, clock,
entities, limits/counts; no endpoint/migration/schema change. All writes remain CSRF/admin
protected, demo-only, monitoring SQLitev3. Scenario evaluation explicitly advances +10s
per step; no wall-time/background/live evaluator. Local notification history is not external
message delivery. Rule revision conflict/reload and idempotent recovery request retries
preserve state semantics. All source data simulated; no original jobs/services/Pis changed.

Current complete Phase6 evidence supersedes earlier incomplete-phase statements. Capabilities
highest phase remains10, recovery_ui/alert_ui nowtrue (includes safe disabled-mode views),
live_power_controls/power_control stillfalse. Two unrelated placeholders remain unchanged.

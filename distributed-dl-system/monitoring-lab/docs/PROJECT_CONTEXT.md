# Project context

Inspection date: 2026-11-18, Asia/Dhaka. Evidence is the actual working checkout,
including existing uncommitted changes. Paths in backticks below are relative to
the enclosing `distributed-dl-system/`, unless stated otherwise.

## Evidence levels

- **Verified source/configuration:** read in this session; proves implementation
  or checked-in configuration, not installed versions, reachability, or deployment.
- **Historical report:** an existing document states a prior result; not rerun here.
- **Proposed:** monitoring design only, described in ARCHITECTURE and API_CONTRACT.
- **Unknown:** requires future authorized inspection; never filled with a guess.

No original Python modules were imported, original databases opened, services
started, worker HTTP requests sent, or hardware contacted during Phase 0.
The user identifies the workers as Raspberry Pi 5; their hardware model was not
queried. Configuration names three workers: `pi01`, `pi02`, `pi03`.

## Verified directory layout

| Existing location | Observed purpose |
|---|---|
| `controller/` | Flask portal, SQLite job store, scheduler, dispatcher, queue, DDP/recovery, power recovery |
| `controller/portal_static/` | Existing HTML, hand-written CSS, vanilla JavaScript including admin/power views |
| `agent/` | Flask worker agent, environment preparation, staging, leases, checkpoint SDK/services |
| `training/` | Built-in dummy/PyTorch/benchmark runners and reference programs |
| `hybrid_storage/` | Artifact/manifests registry, persistent cache, NFS adapters, staging, locality/bandwidth, protected runtime |
| `config/` | Node inventory, storage/NFS/queue/lease settings, job JSON schema, service requirements |
| `examples/` | Submission JSON and student/single-worker/DDP/checkpoint projects |
| `tools/` | Setup/deployment helpers, demos, readiness checks, benchmark evaluation and regression runner |
| `tests/` | Python regression suites and JavaScript UI checks; not executed in this phase |
| `firmware/esp32_power_controller/` | ESP-IDF project, C controller/protocol and example config |
| `docs/`, `reports/` | Design/operations guides and historical experiment/deployment evidence |
| `storage/`, `checkpoints/`, `logs/` | Existing runtime submissions/results, central checkpoints, service logs |
| `.controller-venv/` | Existing service Python environment; left untouched |

`monitoring-lab/` is the new independent project, physically nested here to honor
the permitted write boundary. It shares no runtime state or source imports.

## Frontend/backend and service boundaries — verified

- `controller/student_portal.py::create_app` serves `portal_static/index.html` and
  `/static/*` using Flask. `portal.js` uses DOM manipulation/fetch; `portal.css`
  defines responsive grids/cards, green/light colors, CSS variables and media
  queries. There is no React or TypeScript build involved in these inspected assets.
- `config/runtime-requirements.txt`: Flask `>=3.1,<4`, requests `>=2.32,<3`,
  psutil `>=7,<8`, waitress `>=3.0.2,<4`; these are declarations, not installed versions.
- Portal CLI defaults to `127.0.0.1:8080`; production option uses Waitress.
  `agent/agent.py` is Flask; configured worker ports in `config/nodes.json` are 5000.
- `controller/controller.py` is a read-only terminal dashboard, not the scheduler.
  Scheduling/recovery orchestration runs through `controller/dispatcher.py` and
  `distributed_dispatch.py` with `scheduler.py`, queue policy, and durable job state.

## Worker interfaces — verified source contract

See `agent/agent.py` route handlers; payloads vary with workload/profile.

| Method/path | Response/request shape or behavior | Monitoring treatment |
|---|---|---|
| GET `/health` | `{node,status:"ONLINE",architecture,python,execution_ownership:{protocol}}` | Future allowlisted liveness source |
| GET `/resources` | Resource snapshot detailed below | Future allowlisted resource source; project only safe fields |
| GET `/jobs/status` | `{current_job:null|object}` from worker memory | Exclude initially; raw state can expose another owner's job |
| GET `/jobs/<job_id>` | `{job:object}` or `{error}`/404; optional resume/benchmark data | Exclude initially; no portal tenant enforcement here |
| GET `/jobs/<job_id>/log` | Worker log download | Exclude; sensitive and unstructured |
| GET/POST `/jobs/<job_id>/checkpoint` | Binary/legacy checkpoint transport and uploads | Exclude both; trusted variants can create snapshots even for a GET |
| GET/POST `/jobs/<job_id>/custom-checkpoint` | SDK checkpoint transport | Exclude both |
| POST `/resources/cache-inventory` | HMAC challenge/report; 404 when not configured | Exclude: mutates reporter/controller inventory state |
| POST `/jobs/start`, `/jobs/<job_id>/stop`, `/jobs/<job_id>/lease` | Execution mutations | Always prohibited |

Optional trusted staging/checkpoint services are installed explicitly through
`agent/staging.py`, `checkpoint_service.py`, and `checkpoint_restore_service.py`.
They alter authentication/transport behavior; decorators alone do not enumerate
all effective routes. Never infer monitoring permission from HTTP method alone.

Worker job schema details from `start_job`/`job_with_resume`:

- Common start JSON fields include `job_id`, `job_type` (dummy/pytorch/benchmark/custom),
  `attempt_token` and optional `lease`; custom starts require a `job_id:retry` token
  and, when the lease policy is enabled, an execution lease. Type-specific inputs
  include `duration`, checkpoint interval/path/resume settings, epochs/batch size/
  learning rate/batch delay, `job_config`, `ddp` and `execution_spec_sha256`.
  These are execution inputs, not monitoring endpoints to exercise.
- Base worker job object contains `job_id`, `job_type`, `status`, `pid`,
  `attempt_token`, `lease`, `started_at`, `checkpoint`, `log`, plus workload-specific
  job details and eventual completion fields. Repeated matching starts can return
  `{job,message:"Already started"}`; another occupied worker returns 409.
- Detail reads can add `resume` only when the trainer acknowledgment matches the
  active process/attempt, or `benchmark_result` for a benchmark job. This is recent
  worker-memory state, not durable controller history or tenant authorization.

`/resources` fields:

- Top level: `node`, `ip`, `status`, `node_state` (`IDLE`/`BUSY`), `timestamp`
  (Unix seconds), `current_job`, `allocation`, `execution_ownership`.
- `slots:{total:1,available:0|1}`, `gpu:{total,available}`.
- `cpu:{available_cores,usage_percent,logical_cores,physical_cores,frequency_mhz}`;
  CPU percent samples for 0.2 seconds. Available cores become zero when busy.
- `memory:{total_gb,available_gb,used_gb,usage_percent}` and
  `disk:{total_gb,free_gb,usage_percent}`. Values named `gb` are actually rounded
  GiB (`bytes / 1024**3`); disk is filesystem `/`, not cache/NFS capacity.
- `network:{interface,upload_mbps,download_mbps}` uses byte-counter deltas and
  decimal megabits/second over time since the previous caller's sample. First or
  missing-interface sample returns zero; not a measured zero-traffic guarantee.
- `temperature_c` reads `/sys/class/thermal/thermal_zone0/temp`, nullable on failure.
- Resource calls update process-local network sampling state; they do not launch
  jobs or write durable state in the inspected handler. Extra pollers change the
  averaging interval; label it and keep polling modest.

## Scheduler/job structures — verified

`controller/job_store.py` defaults to `controller/jobs.db`. With
`DL_CONTROLLER_STATE_ROOT`, it uses `<state-root>/jobs.db` after protected-local-root
validation. `scheduler.py` permits an explicit `DL_NODES_CONFIG` inventory override.
Do not assume the checkout database/configuration is the installed pilot's source.

- `jobs`: `job_id`, `status`, `duration`, node id/IP, created/scheduled/started/finished
  times, return code/error; migrated fields include `job_type`, JSON `job_config`,
  checkpoint path/time/size, retry/max-retry counts, last error/update time, owner,
  storage path/manifest digest, staged/queued times, queue reason/cancel time.
- Related tables: `job_attempts`, `job_environments`, `resource_reservations`,
  `distributed_attempts`, `job_ranks`, `node_generations`, `execution_leases`,
  `owner_service`; hybrid schemas add storage bindings/staging/checkpoint records.
- Types include `dummy`, `pytorch`, `benchmark`, `custom`. Custom job configuration
  comes from validated versioned specs (`controller/job_spec.py`, `config/job.schema.json`)
  with entrypoint, resources, execution mode/workers and recovery settings.
- Validated submission v1 requires `schema_version`, `name`, `project`, argv-list
  `entrypoint`, nullable `dataset`, `execution:{mode,workers}`,
  `resources_per_worker:{cpu_cores,memory_gb,gpus}`, `environment:{requirements,python?}`,
  and `recovery:{mode,interval_seconds?,max_retries?}`. Single mode requires one
  worker, distributed at least two; recovery mode is restart/checkpoint. Owner is
  assigned by the authenticated portal rather than trusted from submission JSON.
- Pending states: `RECEIVED`, `STAGED`, `READY`, `QUEUED`, `HELD`; active:
  `SCHEDULED`, `RUNNING`, `CANCELLING`; terminal: `COMPLETED`, `FAILED`, `CANCELLED`.
  Portal preparation and STAGING/RECOVERING display phases are separate from job status.
- `queue_policy.py::fair_order`: owner turns, FIFO within owner, aging and
  persisted last-service ordering; dispatcher checks feasibility. Checked-in policy:
  max active per owner 3, max pending 20, aging 300 seconds. Code fallback active
  limit is 1; distinguish file settings from defaults.
- `scheduler.py`: exclude unavailable/busy/reserved/disallowed/unhealthy nodes;
  require CPU/memory/GPU fit, rank by lowest CPU then highest available RAM.
  Explicit locality objects and hybrid scheduling modules support optional policies.
  One exclusive worker slot; DDP reserves multiple workers/ranks as a group.
- Checked-in lease policy: enabled, duration 30 seconds, renew every 5 seconds.
  Generation/token fencing and group recovery are controller/worker responsibilities.
  Monitoring must never reconstruct scheduling authority or renew execution leases.

## Cache registry and NFS — verified

- `config/storage.json` selects `legacy`, `worker_cache_enabled:false`,
  `storage_aware_staging:false`, `scheduler_policy:"resource"`.
  `hybrid_storage/config.py` has distinct legacy/controller/trusted-staging gates;
  enabling a flag is not proof the ordinary entrypoint can run the pilot.
- `registry_schema.py` defines `storage_artifacts`, manifests/entries/owners,
  datasets/versions/readers, and job input bindings. Immutable SHA-256 artifacts
  and dataset versions are distinct from worker cache observations.
- `cache_registry_schema.py` defines workers, cache identities, sessions, entries,
  events and migrations. Entries track digest, size, verification, epoch and sequence.
- `cache_inventory.py` owns sessions with controller epoch, worker boot identity,
  sequence and full-snapshot reconciliation. Fresh ACTIVE authenticated inventory
  is advisory; stale/untrusted rows do not prove cache hits or scheduling eligibility.
- Worker-local `worker_cache.py` has a separate persistent SQLite inventory
  (`cache_meta`, `cache_objects`, `cache_pins`) and service-protected local roots.
  Object state is verified/missing/corrupt with size, verification/use timestamps
  and fingerprints; pins bind job/attempt references. A digest alone is not access
  authorization and verified opens hash bytes. Monitoring must not open/repair
  worker cache content or confuse this local database with the controller registry.
- `inventory_protocol.py`: request-bound HMAC-SHA256 on POST
  `/resources/cache-inventory`; operator-provisioned worker keys; 1 MiB/4096-entry
  limits; reports v1/v2/v3, with optional transfer telemetry and v3 NFS metadata.
  Events include FULL, CACHE_ADDED, CACHE_REMOVED, HEARTBEAT. HMAC is not encryption.
- `controller/cache_inventory.py::InventoryHeartbeat` and registry startup/polling
  can create locks, fence sessions and write DB records. They are not reusable
  monitoring readers. `StorageMetrics` and `SchedulerMetrics` are optional bounded
  process-local instrumentation, not universal existing metrics HTTP endpoints.
- `controller/admin_storage_view.py` provides bounded read-only projections for
  inventory age/status, verified bytes, disk, dataset coverage, NFS observations and
  recent staging history. Missing tables/data remain null/unknown. It reports
  observations, not actual scheduler eligibility. Its route is admin-only.
- Server source roots: `/srv/ml-shared/objects` (input-only export) and `.publish`
  under `/srv/ml-shared`; client mount `/srv/mlnfs/inputs`. NFS 4.1/TCP, read-only,
  root_squash on export, client `nosuid,nodev,noexec,hard,sec=sys`.
  NFS is for trusted input staging to persistent local cache/private workspaces;
  trainer outputs/checkpoints/results are local and separately published/fenced.
- Checked-in NFS config selects pi02/pi03; pi01 LAN address is null. Node inventory
  separately contains three 100.x addresses on port 5000. These are distinct profiles.
  Do not auto-discover/rewrite them or claim all three have NFS.
- `nfs_mount.py` checks kernel mount metadata without opening files on NFS.
  Mount presence does not establish successful I/O. Transfer metrics measure verified
  application payload/copy duration including overhead, not physical wire bandwidth.

## Storage and training/recovery formats — verified

- Existing filesystem metadata showed `controller/jobs.db`, `jobs.db-wal`,
  `jobs.db-shm`, plus `storage/jobs/`, `storage/portal/`, `storage/benchmarks/`.
  Contents/accounts and live DB schema/rows were not opened.
- Legacy custom workspace uses `submission.json`, `manifest.json`, project/data,
  and mutable `checkpoints/`, `logs/`, `results/` (`job_storage.py`). Worker runtime
  uses `worker-storage/` unless explicit protected service roots redirect state.
- Built-in PyTorch `training/pytorch_job.py::save_checkpoint` uses atomic `.pt`
  replacement, `checkpoint_version:2`, job/epoch/next_batch_index/global_step,
  model/optimizer state dicts, loss/completed/save_reason/hostname/timestamp.
  Resume loads model and optimizer and skips already processed batches.
- Dummy `training/demo_job.py` saves atomic JSON with job_id/progress/duration/
  completed/hostname/updated_at; `controller/checkpoint_store.py` stores legacy JSON
  centrally. This progress is a demonstration workload, not measured ML accuracy.
- Custom SDK `latest.dlckpt`: uncompressed ZIP `metadata.json` + `state.pt`.
  Metadata `format_version:1`, job/manifest/attempt/compatibility identity,
  global step, completed flag, state SHA-256, creation time and optional lease fence.
  State contains model/optimizer/optional scheduler, progress and RNG state.
- DDP `latest.ddpckpt`: `format_version:2`, `kind:"ddp"`, metadata plus every
  `rank-N.pt`; group/world-size/checkpoint identity, per-rank hashes and complete
  acknowledgments, optional rank fences. Incomplete groups are not committed recovery.
- `hybrid_storage/checkpoint_schema.py` and publication/restore code separate
  candidate metadata from trusted committed checkpoints. Copy/launch is not resume
  acknowledgment; use `recovery_view.py`/records to distinguish stages.
- Built-in loss/accuracy are printed to logs. Arbitrary student programs do not
  have a guaranteed loss/accuracy schema. Example summaries are workload-specific.
- `controller/job_timing.py` writes `results/system-timing.json` with schema version 1,
  seconds, controller wall intervals, per-attempt observations and optional final
  trainer loop/program durations. DDP trainer durations use the slowest rank;
  missing instrumented summaries yield null. Failed-attempt end can be detection time.
- `recovery_events`: id/job/type/node/event_time/details_json (`recovery_metrics.py`).
  `get_events` calls table initialization: do not call it from monitoring.
  Recovery reports use explicit failure-injection timestamps and prior checkpoints;
  no injection record means fault-to-detection latency is unavailable.

## Authentication/roles and original APIs — verified

- `storage/portal/users.json` holds Werkzeug password hashes, `session.key` signs
  Flask cookies; private `admins.json` grants explicit existing owners admin access
  (`portal_admin.py`). Missing/invalid admin grants fail closed; no public role grant API.
- Portal uses HttpOnly, SameSite Strict cookies, 8-hour permanent sessions, CSRF
  header on non-GET `/api/*`, login rate limit, no-store, CSP and nosniff.
- `/api/session`, `/api/login`, `/api/logout` manage original authentication;
  `/api/overview` filters custom jobs by session owner and projects aggregate capacity.
  `/api/jobs/<id>` and logs/results/actions use owner checks; inaccessible jobs are 404.
  Admin status does not automatically remove those owner checks.
- GET `/api/admin/storage` is admin-only. `/api/power/*` is admin-only, including
  node/history/request reads; POST wake additionally uses original CSRF checks.
- Worker machine APIs do not implement portal student sessions. Raw `current_job`,
  errors, paths, attempt/lease objects and logs must not leak into student projections.

## ESP32 — verified source versus historical evidence

Current working files include `controller/power_{api,config,recovery,repository,transport}.py`,
power assets, configuration examples and `firmware/esp32_power_controller/`.
`student_portal.py` registers the manager/API; `PowerSettings` defaults to mock.
MQTT transport is opt-in, uses TLS/MQTT v5 and bounded commands/receipts. Firmware
targets ESP32-S3 with GPIO10 and a bounded power-button pulse; this is not a measured
power-consumption sensor. Manager/history persist to the original database.

**Historical reports, not rerun:** `docs/remote-recovery-verification.md` dated
2026-11-18 reports 181 selected unittest cases plus a checkpoint script and a host
firmware-policy check. It explicitly leaves ESP-IDF target build, real broker/device
communication, flashing, electrical/wiring checks and physical Pi recovery unverified.
It says the installed hybrid pilot was not deployed/restarted for this change.

`docs/storage/64-v8-pilot-deployment.md` dated 2026-11-11 reports a two-worker
pi02/pi03 v8 deployment, separate local state under `/var/lib/dl-hybrid-pilot/<release>/`,
app under `/opt/dl-hybrid-pilot/<release>/app`, NFS/cache and single/DDP recovery
acceptance; pi01 was deferred. This is historical deployment evidence, not present
health or verification that the source checkout matches installed services today.

## Assumptions and unknowns

- Assumption: the monitoring service will run on the controller laptop; verified
  installed service paths/permissions/ports must precede any live adapter activation.
- Unknown: current worker reachability, installed release, active profile/inventory,
  live DB schema/permissions/WAL conditions, NFS health, clock skew, port 8091 availability.
- Unknown: which summaries contain usable training metrics and whether any scheduler
  or transfer process-local observations are durably exported by the active runtime.
- Unknown: monitoring-specific account provisioning and trusted owner mapping;
  original credentials/roles must not be copied or implicitly inherited.
- At Phase 0 no monitoring application existed. See the Phase 1 update below;
  metric APIs, polling intervals and retention remain future design.

## Existing working changes preserved

At inspection start: 10 tracked paths modified and 20 untracked status entries
(including the firmware directory), mostly remote recovery plus checkpoint/docs/test
work. These predate this task. A 482-file source/status fingerprint was captured
for the final isolation comparison; see `handovers/phase-00.md` for scope/results.

## Phase 1 implementation update — 2026-11-18

The independent monitoring foundation now exists under monitoring-lab: React +
TypeScript + Vite, ten placeholder routes and responsive shell, Flask factory/
Waitress, public v1 health/capabilities and a separate local SQLite schema v1.
The original frontend was read only to establish palette/layout styling; no assets
are shared at runtime. Defaults 127.0.0.1:8091 and demo were verified by startup
tests. Live configuration has no sources/collectors. No training/job/cache/power
data or monitoring authentication is implemented yet. Read current STATUS, API
implementation markers and handovers/phase-01.md for current evidence; original
findings above remain source evidence, not a present cluster-health claim.

## Phase 2 implementation update — 2026-11-18

Demo cluster/node dashboards now serve deterministic monitoring-owned replay via
backend/monitoring/demo.py and dashboard_api.py. Overview/node/history/latest data
and demo_auth.py synthetic identities are new monitoring interfaces, not discovered
original APIs. All original findings above retain their source/historical/unknown
classification. CPU/RAM/network/temperature/filesystem data, processes, NFS rows,
jobs and logs shown in the demo are simulated fixtures, not real worker evidence.
No original module/config/state, OS process list, NFS mount or log is queried.
Live mode data stays unavailable. SQLite remains monitoring schema v1; session
keys are monitoring-owned 0600 files. See current API_CONTRACT/STATUS and phase-02.md.

## Phase 3 implementation update — 2026-11-19

The independent monitoring app now implements demo NFS Storage at /nfs and three
monitoring-only admin APIs (snapshot/history/schema). These are **new monitoring
interfaces**, not discovered worker routes or existing RPC exporters. nfs_schema.py
and NfsCollector define a future per-client-mount counter contract. Only deterministic
DemoNfsCollector exists; no procfs parser, SSH, network, mount, payload read/write or
original observation/DB import is performed.

Verified monitoring source: nullable unsigned64 counters, timestamp/epoch/scope
validation, delta rates, reset/missing gaps, weighted RTT/retry fraction and explicit
mount coverage; charts consume backend results. Demo readonly inputs and synthetic
writable scratch do not alter or describe the existing NFS export configuration.
The independent NFS replay may show clients healthy while the older cluster replay
has stale/offline workers; this is disclosed in the page. Server counters and direct
server health remain not measured. Database schema stays v1; no sample retention.

Original source findings above remain unchanged: mount metadata observations and
verified-copy telemetry are not per-mount NFS RPC/payload counters. No live availability,
installed kernel/mountstats schema, per-operation RPC export or network reachability
was established in this phase. Primary kernel/nfs-utils semantics references are
listed in METRICS_CATALOG; they do not prove deployment support. Current commands,
results and limitations are recorded in STATUS and handovers/phase-03.md.

## Phase 4 source inspection and monitoring update — 2026-11-19

Re-read original cache_registry_schema.py, cache_coverage.py, dataset_manifests.py,
worker_cache.py, cache_eviction.py and controller/admin_storage_view.py as source only;
no original Python import, DB connection, cache payload read or helper execution.
Verified: registered coverage is based on unique whole-file immutable digests/sizes;
VERIFIED registry entries require verified_bytes=size_bytes and verification metadata.
Current trusted full inventory/epoch/session/sequence/freshness is needed. Admin storage
bounds current heads and history. Worker cache has separate verified objects/pins;
eviction code is operational, not a safe monitoring helper. CACHE_REMOVED is an
inventory change, not sufficient proof of eviction cause. No verified per-range chunk
coverage or FS-Cache exporter was found in these inspected interfaces.

New monitoring-only CacheRegistryAdapter and demo cache APIs expose file and optional
verified-chunk evidence, independent FS-Cache fixtures and dataset analytics. Chunk support
is a future adapter capability demonstrated synthetically, not a change or capability
claim for the original implementation. The 502MB distribution is proven by500MB+2MB
files; a distinct immutable version demonstrates verified chunk coverage. Shared content
and aliases are deduplicated; missing metadata and stale/unavailable registry remain unknown.
Logical local/remote demand and one-reuse savings estimates are not measured wire bytes.
No live cache/FS-Cache source or parser exists; all actual deployment/configuration,
export availability, chunk trust and kernel profile remain unverified. Original services
and databases remain untouched. SQLite stays monitoring v1; no cache persistence added.

## Phase 5 source inspection and monitoring update — 2026-11-19

Read original controller/scheduler_metrics.py::SelectionDecision: optional process-local
bounded observations include counts, selected nodes, policy and optional candidate/filter
traces. trace_nodes=false omits per-node details. This is not a verified durable historical
reason API; monitoring must not rerun scheduler.py to invent an old explanation.
Read scheduler.py candidate resource/selection code and job_store.py attempt/rank schemas:
job_attempts and job_ranks bind job/retry/rank/node identities; status is separate from
recovery/display phase. No store initializer or selector was imported/executed.
Read recovery_view.py: selected checkpoint, copied inputs, trainer restoration and resumed
state are distinct controller observations. Built-in pytorch_job.py records step/epoch/loss
and checkpoint metadata; arbitrary user workloads have no guaranteed loss/accuracy or
processed-sample export. Current live records, reasons, rank instrumentation and profiles
remain unknown. No original DB, log, checkpoint payload or real job was read.

Monitoring now provides new demo-only JobMonitoringAdapter/SchedulerDecisionAdapter and
jobs/history/checkpoint/event/log/scheduler APIs. These are monitoring interfaces, not
newly discovered original endpoints. Six realistic synthetic jobs include single-worker
recovery, three-worker DDP, queue and terminal cases. Coordinator/rank metrics, missing
sync telemetry, incomplete checkpoints and absent scheduler reasons retain explicit scope
and provenance. All times/windows are replay-relative; no telemetry persists. Source files
and actual job/scheduling/cache/recovery state remain unchanged. SQLite stays monitoring v1.

## Phase7 source-verified monitoring state — 2026-11-20

Recovery found interrupted Phase6 backend code and SQLite v2, but no recovery/alert UI
or completed verification; old HANDOFF/STATUS still claimed Phase5. Phase6 remains
IN_PROGRESS. This is a monitoring project discrepancy, not new evidence about deployment.

Phase7 adds /experiments and /reports, monitoring-owned immutable record table(v3),
CSV/JSON imports/exports, conservative cohort comparisons and seven report projections.
User-reported inputs remain unverified; twelve fixed simulated fixtures are separate.
No experiment is run, real source opened, or existing result reconstructed. Reports read
pure earlier replay views plus monitoring-owned alert/recovery records. Live still disabled.
No original source/DB/service/hardware observation was made in this implementation phase.

## Phase8 inspected interfaces and actual verification — 2026-11-21

Source verified:agent GET /health,/resources only for this scope; no per-core/swap/
uptime/NFS endpoint. Resource fields/units remain as recorded above; shared network
sampler update is process-local, so polling resources explicit and rates omitted.
DL_NODE_ID or hostname supplies node identity; adapters require exact configured piXX.
Checked-in nodes.json gives three Tailscale addresses; NFS clients config gives alternate
pi02/pi03 LAN addresses and a separate NFS server address. This does not establish Pi
server placement. No original import/DB change or configuration rewrite was performed.

Actual bounded GET check:pi01 identity/health/resources and normalized adapter PASS.
Pi02/pi03 inspected Tailscale and alternate LAN requests failed/timed out, verification
PENDING. No sidecar installed; all real Pi per-core/swap/uptime/NFS metrics PENDING.
Local Linux16core/memory/uptime/NIC/root sampler run is local-validation-host evidence
only, with thermal unavailable and empty NFS catalog. No real NFS I/O probe or job run.


## Phase9 actual source inspection — 2026-11-21

Verified by reading source files, not importing modules or opening original databases:

| Source | Verified structure / limitation |
|---|---|
| controller/job_store.py | jobs owner/status/job_type/config/timestamps/retry/queue/checkpoint fields; job_attempts and job_ranks bind jobs/attempts/ranks/nodes. get_connection sets WAL; initializer alters/backfills schemas. Never call for monitoring. |
| hybrid_storage/registry_schema.py | Immutable storage_artifacts, storage_manifests/canonical bytes, storage_manifest_entries, owned storage_datasets/version heads, dataset reader ACLs and storage_job_inputs bindings. |
| hybrid_storage/dataset_manifests.py | Canonical schema1 dataset-manifest identity/version/owner, paths, whole-file SHA256 and sizes. No trusted chunk map. |
| hybrid_storage/cache_registry_schema.py | Enrolled worker/auth principal, cache identity epoch, current full session inventory/sequence/freshness and whole-file VERIFIED entries. verified_bytes=size_bytes; other states have0. CACHE_REMOVED lacks object/cause for an eviction history. No lookup hit counters. |
| controller/admin_storage_view.py | Read projection requires trusted fresh session/worker/epoch/full snapshot; advisory inventory is not scheduler eligibility. Current controller epoch must come from trusted publisher, not historical rows. |
| hybrid_storage/checkpoint_schema.py | Optional hybrid_checkpoint_publications journal, owner/job/attempt/worker/kind/phase/global_step/completed/size/times and head revision; contains sensitive fences/metadata. COMMITTED != trainer restore. |
| controller/recovery_metrics.py | Optional recovery_events job/type/node/event_time/details_json; arbitrary details may contain tokens/paths. Only safe headers projected. |
| controller/recovery_view.py and dispatcher.py | Controller recovery/copy/checkpoint observations distinct from physical failure and confirmed training restore; legacy path/size alone gives no training series. |
| controller/scheduler_metrics.py | Opt-in bounded context-local in-memory diagnostic decisions, counts, selected/candidate/filter/policy fields. No durable owner/job/timestamp history or historical reason API. Never rerun selector. |
| controller/job_timing.py | Already-written schema1 results/system-timing.json with explicitly scoped seconds, final-attempt DDP max-rank duration; helpers themselves can write and are never imported. |
| examples/classification_project,ddp_project,scheduling_project,checkpoint_project/train.py | Optional final summary.json fields; DDP additionally records rank/world_size/sample counts/loop duration. No guaranteed timestamped training history. |
| training/reference/tiny_cnn_train.py | Exact Worker/Epoch/Loss/Acc log line can expose per-file rank epoch history; no sample timestamps/attempt identity. No raw logs exposed. |
| controller/student_portal.py | Original cookie auth/owner checks are not independent monitoring authorization; some reads call ordering/report/cache helpers. Not reused. |

Phase9 implements these projections only from operator-published coherent sealed images
under monitoring-lab/var, in-memory query-only SQLite and owner-bound approved artifacts.
No original DB/API/backup/migration/helper/pickle access. Ownership must exist before any
private projection; unmapped/other owner denied, no application admin bypass or token reuse.
Shared-reader datasets deferred conservatively. No actual private snapshot or verified
owner grant was provided. Deployed schema/record availability, backup pipeline, controller
epoch and actual owner authorization remain **unverified**, not inferred from source.
See LIVE_APPLICATION_DATA for provisioned source profiles and future instrumentation.


## Phase10 final review — 2026-11-29

Monitoring source/tests confirm four original placeholders (/checkpoints,/recovery,
/power,/settings), no alert page, backend-only Phase6 simulator/alerts.13top-level routes
are now tested. Readiness is feature-specific, not blanket production integration.
Original portal nav#navigation uses hash/data-page links in portal_static/index.html;
portal.js calls original /api. Monitoring BrowserRouter/assets/API paths root-based;
no existing sidebar link, prefix mount, iframe/SSO/proxy or shared original auth added.

Phase10 changes only monitoring:Host/CSRF/token/sidecar exposure hardening, read transaction
locks, due-only poll executor, negotiated synthetic-history gzip, lazy accessible chart
tables, own-DB backup and local measurement utility. No migration/retention/live metric
instrumentation. Source/fixture/browser verification is distinct from actual Pi/private
production availability. See new integration/deployment/results/limitations docs.


## Resumed Phase6 completion — 2026-11-29

Explicit user assignment closes the Phase6 gap recorded in Phase10 review. Functional
/recovery,/power and new /alerts now cover demo node/agent/ESP32/power distinctions,
recovery/checkpoint/migration evidence, all8alert rules/configuration/evaluation/filters/
ack/history and local notifications. Only /checkpoints,/settings remain placeholders.
Original architecture/findings unchanged; no actual ESP32/power/live alert instrumentation
added. Backend deterministic observations and monitoring SQLitev3 are reused unchanged;
no original DB/service/source import, Pi call, deployment or integration. Later phases
remain intact; old statements about missing Phase6 UI are historical.

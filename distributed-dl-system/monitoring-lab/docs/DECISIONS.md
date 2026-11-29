# Architecture decisions

Dates use Asia/Dhaka. These decisions guide later implementation; Phase 0 creates
documentation only. Changes require a dated superseding entry, not silent history edits.

| ID / date | Decision | Rationale and consequence |
|---|---|---|
| ADR-001 / 2026-11-18 | Use nested `monitoring-lab/` as a standalone project boundary | Only allowed new-file location in this workspace; logical independence does not require a new Git repo now. Never edit enclosing project. |
| ADR-002 / 2026-11-18 | React + TypeScript, Flask, local SQLite | Required stack; typed presentation and a small local service/storage boundary. No stack/dependency installation in Phase 0. |
| ADR-003 / 2026-11-18 | Serve same-origin frontend/API on loopback port 8091 | Independent launch, avoids original portal's default 8080 and cross-origin cookie coupling. Port availability remains unverified. |
| ADR-004 / 2026-11-18 | Default to deterministic offline demo; live is startup opt-in | Demonstrate without Pis or original runtime files. Demo constructs no live adapters; live failure never creates simulated fallback. |
| ADR-005 / 2026-11-18 | Preserve per-metric origin and derivation | Actual, simulated, derived, historical, stale and unavailable observations need unambiguous meaning across storage/API/UI/export. Mode alone is insufficient: original power mock records can contain actual health probes. |
| ADR-006 / 2026-11-18 | Observation only, including ESP32 | No jobs/leases/cache reconciliation/NFS probing/power control. HTTP GET can still mutate; checkpoint transport is excluded. |
| ADR-007 / 2026-11-18 | Independent monitoring authentication and explicit owner mapping | Original session keys/accounts/admin allowlists remain untouched; student access is filtered server-side and global infrastructure is admin-only. |
| ADR-008 / 2026-11-18 | Read existing records through narrow adapters; no parent source imports | `job_store.get_connection`, `recovery_metrics.get_events`, cache registry ownership and portal creation can write. Import/reuse is not a safe read boundary. |
| ADR-009 / 2026-11-18 | Prefer stable operator-supplied snapshots for DB-based sources | Strict zero writes must include WAL/SHM. Do not apply immutable semantics to an active DB or main-file-only copies. Direct live DB access remains gated on demonstrated safety. Snapshot age must be visible. |
| ADR-010 / 2026-11-18 | Namespaced versioned `/api/monitoring/v1` contract | Avoid original `/api/*` assumptions and leave a future reverse-proxy/service boundary without integrating today. |
| ADR-011 / 2026-11-18 | Read JSON checkpoint metadata only | Monitoring does not need tensor state; deserializing `.pt`/pickle adds unnecessary execution, dependency and I/O risks. Metadata is still untrusted, bounded input. |
| ADR-012 / 2026-11-18 | Separate source evidence, historical reports and present runtime | Checkout legacy settings differ from reported two-worker hybrid deployment; pi01 support and present hardware health cannot be inferred from prior reports. |
| ADR-013 / 2026-11-18 | Use polling and bounded local history before streaming | Three workers do not require a message bus. Start at 5-second resources/10-second job/cache observation reads; measure overhead and retain resets/window semantics. |
| ADR-014 / 2026-11-18 | Tentative retention: 7-day resources, 30-day job/events | Keeps local SQLite manageable; tune in Phase 7 with measured volume. Only monitoring-owned records can be pruned. |
| ADR-015 / 2026-11-18 | Explicit phase gates and permanent completion reports | Every phase updates memory and records actual checks. Phase 0 stops after documentation; Phase 1 requires a new user instruction. Integration/deployment is outside this roadmap's authorization. |
| ADR-016 / 2026-11-18 | Mandatory context recovery and session-end handovers | User-mandated ordered recovery, source/test evidence over documentation, behavior tests, and memory/handover updates at every session end, including incomplete work. Standard statuses are NOT_STARTED, IN_PROGRESS, BLOCKED, COMPLETE_VERIFIED; completion requires tested acceptance. Supersedes ADR-015's completion-only reporting timing and earlier status labels, without changing phase scope or product/API contracts. Save partial state before budget exhaustion; report changed files and a suggested commit message, never commit/push without explicit authorization. |
| ADR-017 / 2026-11-18 | Expand Phase 1 to the explicitly requested shell and ten placeholder routes | User's Phase 1 assignment supersedes the earlier minimal scaffold-only limit. Build responsive branded navigation, routing, loading/error/retry, and honest placeholders now; Phase 3 later implements feature views. Routes: /, /nodes, /jobs, /scheduler, /checkpoints, /recovery, /cache, /nfs, /power, /settings. No metric simulation or collectors yet. |
| ADR-018 / 2026-11-18 | Implement only health/capabilities under the v1 API envelope | All other proposed APIs remain JSON 404 and expose no private data. Capability booleans explicitly disable authentication, metrics/history, collectors/live sources and power control. Live configuration selects a separate DB/mode indicator but activates no source. |
| ADR-019 / 2026-11-18 | Transactional SQLite v1 and owned Linux process lifecycle | SQLite holds only schema_migrations and app_metadata(mode); checksum/version and mode checks reject incompatible reuse. Resolve database paths beneath monitoring-lab. Waitress serves built Vite assets/API. Start/stop uses a local operation lock and PID start identity, never port-based killing; SO_REUSEADDR permits immediate restart. Non-loopback binds remain rejected. |
| ADR-020 / 2026-11-18 | Lock independent dependencies and explicitly localize package state | Python direct/complete locks and pnpm lockfile pin the tested environment. pnpm 11 ignores non-registry .npmrc settings; use pnpm-workspace.yaml cache/store and explicit stateDir. The initial task-created global pnpm store/cache/state were moved into monitoring-lab/.cache; subsequent install used the local store. No original environment is reused. |

Resolved in Phase 1: Vite, React/TypeScript, independently locked Python/JS dependencies.
Open decisions: monitoring account provisioning/owner mapping in Phase 2, live installed source/profile in Phases 4–6,
safe authenticated original GET access if needed, and concrete performance/retention
budgets in Phases 7/9. None blocks documentation completion or authorizes runtime work.

## Phase 2 assignment — 2026-11-18

- ADR-021: The user's Phase 2 scope supersedes the earlier auth-first roadmap: implement
  functional demo cluster/node dashboards now, with eight inspector tabs and backend
  history. Other pages stay placeholders. Add minimal demo-only identity/role policy
  to preserve the proposed Student/Admin API boundaries; live account integration stays deferred.
- ADR-022: Backend-owned deterministic time-indexed fixtures, no frontend random
  data, collectors or hardware connections. Requests sharing snapshot_at produce
  coherent summaries/cards/history. Healthy pi01, stale pi02, offline pi03 and a
  missing thermal reading are explicit replay scenarios, not hardware statements.
- ADR-023: Reusable local SVG charts use backend samples and gaps, accessible point
  tooltips and explicit units; no new chart dependency. Historical API keeps the
  v1 metric envelope, validates range/step/identity, and never fills null with zero.
- ADR-024: Demo session bootstrap supplies a synthetic student identity. Switching
  to synthetic administrator is explicit and CSRF-protected; no automatic admin.
  Processes/storage/NFS/logs require admin, jobs filter by owner before counts,
  and live data routes stay unavailable. These identities never authenticate in live mode.

## Phase 3 NFS assignment — 2026-11-19 (Asia/Dhaka)

- ADR-025: The user's explicit Phase 3 NFS scope supersedes the generic dashboard
  plan. Build only /nfs, its schemas, counter transforms, demo collector interface,
  fixtures and namespaced admin APIs. No live adapter, Pi connection or NFS probe.
- ADR-026: Rates are deltas of per-client-mount cumulative NFS payload/RPC counters,
  divided by actual elapsed time. Changed mount identity/epoch, decreases, missing
  counters, unavailable mounts, invalid time and oversized gaps produce nulls/flags.
  Mean RTT is delta cumulative RTT / delta RTT observation count, not a sum of means.
- ADR-027: Read/write mean NFS READ/WRITE payload bytes, not read(2)/write(2) bytes,
  interface traffic or RPC header bytes. RPC retransmission rate uses retries/second;
  the separately labeled retry fraction uses retries/all transmissions (not calls).
  It is not the nfsiostat retransmissions-per-operation percentage.
- ADR-028: All NFS routes are demo-admin-only. The independent NFS scenario replay
  has its own source ID and explicit topology/fixtures, never claims current worker
  reachability from the cluster replay. Synthetic read-only inputs plus an explicitly
  synthetic read/write scratch export exercise write charts without claiming the
  original input-only NFS deployment accepts writes. Server-side counters remain
  unavailable; health labels reflect client observations, not a server probe.
- ADR-029 (2026-11-19): Encode raw unsigned64 counters as decimal strings/null so
  JavaScript JSON cannot lose integer precision; derive rates in Python only.
  Preserve fractional sample times and scenario-specific epochs in lineage. Keep
  NFS history at <=1000 points/series and <=24h to bound six simultaneous series.
  This is additive to v1; the existing general history API and SQLite v1 are unchanged.
  No new dependency or telemetry persistence is needed for the demo.

## Phase 4 Cache Explorer assignment — 2026-11-19 (Asia/Dhaka)

- ADR-030: The user's explicit Phase 4 Cache Explorer assignment supersedes the
  planned live worker-resource phase. Implement only demo /cache and dataset detail,
  admin cache APIs and CacheRegistryAdapter. No live source, original import or cache change.
- ADR-031: Count immutable unique content once per worker. Whole-file coverage needs
  matching digest/size/verification and fresh complete inventory. Partial coverage
  needs verified, manifest-bound byte ranges; union overlaps, never extrapolate from
  progress/claimed byte counts. Missing authority yields unknown with a separate
  proven lower bound. Empty/missing zero-byte objects require explicit verification.
- ADR-032: Application cache, Linux FS-Cache and NFS storage are separate provenance
  domains. Do not add their bytes/hits or infer FS-Cache hits from read/write operations.
  Physical allocation is unknown unless separately measured; logical application
  utilization uses a stated synthetic capacity. Savings is a one-full-reuse estimate,
  never a measured network reduction or an addition across cache layers.

## Phase 5 Jobs and Scheduler assignment — 2026-11-19 (Asia/Dhaka)

- ADR-033: Implement the explicitly assigned demo Jobs & Training and Scheduler
  Decisions pages, not live record adapters. JobMonitoringAdapter and
  SchedulerDecisionAdapter are read-only protocols with deterministic implementations.
  No original imports, jobs, scheduler execution, DB queries or checkpoint payload reads.
- ADR-034: Filter job identity/owner server-side before counts and every detail,
  history, checkpoint, recovery and log projection; cross-owner IDs return404.
  Global scheduler candidates/resources/cache/reasons are demo-admin-only.
- ADR-035: Bind training metrics to job+attempt+rank and keep attempts separate.
  Job-level DDP loss/accuracy/progress are explicitly coordinator observations,
  not fabricated reductions. Throughput derives processed-sample counter deltas
  over actual elapsed time; global DDP throughput requires every rank aligned and
  instrumented. Missing/reset samples remain null; synchronization metrics stay uninstrumented.
- ADR-036: Checkpoint candidate/copied/committed/restored states remain distinct;
  committed DDP groups require every rank acknowledgment. Resume confirmation needs
  an explicit training-state event. Scheduler reasons/candidates/constraints are shown
  only when present in a labeled synthetic recorded trace, never reconstructed from
  today's resources. Transfer estimates use recorded application-cache evidence and
  an explicit full-copy-per-selected-worker assumption, not measured network savings.

## Phase 6 Recovery and Alerts assignment — 2026-11-19 (Asia/Dhaka)

- ADR-037: The explicit Phase6 scope replaces planned live cache/NFS reads with
  Recovery & Power Monitoring and Alerts & Notifications. Only local, clearly
  SIMULATED power/recovery actions are authorized; no original power manager,
  HTTP/SSH/MQTT/relay/reboot transport exists. Live action endpoints reject before
  auth/DB access; actual electrical power stays unknown regardless of heartbeat.
- ADR-038: Add monitoring-only SQLite migration v2 for alert rules/state/instances/
  lifecycle events and simulator state/actions/recovery evidence. Preserve v1 checksum,
  mode isolation, strict unknown-schema refusal and transactional upgrade/validation.
  No original database or services touched; no raw telemetry retention phase started.
- ADR-039: Alert evaluations use backend-owned deterministic observations on an
  explicit simulation clock, with bounded +10s steps. Consecutive valid observations
  need configured duration; missing/stale/epoch/gap breaks pending duration, never
  resolves an active alert. Threshold hysteresis applies to escalation/downgrade/clear;
  one active instance per rule/source/entity/origin, durable and transactionally deduped.
- ADR-040: All Phase6 infrastructure is admin-only; local mutations require CSRF.
  Threshold edits use optimistic revision checks and explicitly supersede old instances,
  never label configuration change as health recovery. Acknowledgment is idempotent;
  escalation resets it. Notifications are monitoring-local lifecycle history only,
  with no email/push/webhook/MQTT destination or external message.

## Phase 7 Experiments and Reports — 2026-11-20 (Asia/Dhaka)

- ADR-041: The explicit Phase7 assignment supersedes planned retention work with
  experiment records/imports/comparisons and seven report types. Phase6 was interrupted:
  its backend is present but UI/acceptance are incomplete. Do not mark it complete or
  resume unrelated features. Fix capability compatibility and validate migrations as
  Phase7 dependencies; preserve the existing v1/v2 migration checksums.
- ADR-042: Monitoring-only migration v3 persists immutable experiment records, owner,
  provenance and import/run identity. Seed fixed simulated runs in demo only. Manual
  and imported records are user_reported (unverified), never measured/verified by this
  app. Keep these cohorts separate from simulated runs at query and comparison time.
  Students access only their own records; infrastructure reports require admin.
- ADR-043: Comparison requires explicit common protocol, workload, immutable dataset,
  worker count and network conditions. Cache condition and scheduling strategy are
  experimental treatments, disclosed per group; mixed cache conditions within a
  strategy invalidate pooling. Use arithmetic means, sample SD and per-metric n;
  incomplete metric coverage or zero baseline suppresses percentage improvements.
  Comparability is based on submitted metadata, not proof of experimental control or
  statistical significance. No inferred measurements or claims of causation.
- ADR-044: Bound imports to64KiB/100 records, validate all before a transaction, reject
  duplicate owner/run keys atomically. Export canonical CSV/JSON with provenance,
  units and timestamps; CSV text uses reversible formula escaping. Demo reports carry
  SIMULATED watermark even for user-reported inputs, whose unverified origin remains
  explicit. Reports read existing pure demo projections or own DB only; no live reads.

Phase7 verification follow-up2026-11-21: suppress nonfinite percentage overflow as
unavailable, preserving valid JSON; tested with smallest positive float baseline.
CSV template is explicitly unignored inside monitoring-lab because the parent ignores
*.csv; parent .gitignore unchanged. No PDF, retention/pruning or live source added.

## Phase8 Live Node and NFS assignment — 2026-11-21 (Asia/Dhaka)

- ADR-045: Explicit Phase8 replaces planned ESP32 observation with read-only node/NFS
  adapters and optional standalone Linux sidecar. No Pi install, SSH, existing-agent
  restart, NFS configuration change or job operation. Existing Phase6 remains incomplete.
- ADR-046: Demo starts no live transport. Live uses configured sources only; hybrid
  keeps demo routes and a separate /live workspace/API. Synthetic identities never
  authorize actual metrics. Independent configured admin/student bearer tokens are
  memory-only in UI; students get aggregate capacity only, detailed nodes/NFS admin-only.
- ADR-047: Poll fixed GET paths on configured literal-IP base URLs, disable proxies/
  redirects, bound bodies/time/concurrency, no source URL from requests. App factory
  constructs inert runtime; only entrypoint explicitly starts poll thread. GET APIs read
  bounded memory history, never trigger outbound polling. Separate agent/sidecar failures.
- ADR-048: Legacy /resources updates its shared network sampler and blocks CPU0.2s.
  Polling it is explicit configuration; drop job/allocation/lease/IP fields and reject
  agent network rates as caller-window ambiguous. Prefer independent sidecar counters.
  Approximate rounded GiB values remain labeled. Never infer electrical power from health.
- ADR-049: Optional dependency-free sidecar reads bounded /proc and CPU thermal sysfs;
  statvfs only confirmed local root, never NFS paths. Expose cached authenticated GET
  snapshot, no command or arbitrary path API. Per-NIC counters/rates, no implicit NIC sum.
  NFS mountinfo/mountstats supported versions, per-mount completed-RPC cohort, READ/WRITE
  server payload bytes, ms-to-microsecond RTT normalization. Missing/reset/schema/remount/
  namespace/boot/process epoch changes produce gaps, deltas use monotonic sample time.
- ADR-050: No SQLite migration. Bound in-memory live histories reset on restart with
  first-sample gaps. Retain old observations as stale on failures; never demo fallback.
  Mount presence is metadata, not proof of NFS I/O health. Server addresses/aliases are
  config metadata, never assumed Pi role or automatically probed. Hardware tests may
  remain PENDING under the explicit user acceptance exception, with fixture evidence.

## Phase9 Live Application Data Adapters — 2026-11-21

- ADR-051: Explicit Phase9 replaces planned generic hardening with read-only cache/
  dataset/job/summary/checkpoint/recovery/scheduler adapters. No original import,
  schema change, instrumentation, service call or payload deserialization. Phase6
  remains incomplete. Source findings refer to inspected code, not deployed schemas.
- ADR-052: Never open an active original SQLite/WAL file:even read-only opens can
  touch sidecars. Accept only operator-provided coherent, sealed rollback-mode SQLite
  images under monitoring-lab/var, referenced by a hash/capture-time publication.
  Read bounded regular no-follow/non-hardlinked files, verify hashes/stability and
  deserialize into query-only, authorizer-restricted memory SQLite. No source DB API,
  backup/checkpoint helper or main-file-only WAL copy. Atomic publication updates
  are detected per request; old capture times cannot be renewed by file mtime.
- ADR-053: Actual application endpoints default disabled. Separate expiring owner-only
  bearer grants are provisioned by a trusted operator with actual owner authorization;
  no automatic mapping, multi-user app-admin role, demo identity or infrastructure-token
  reuse. Filter jobs and every child query by exact owner before counts/serialization.
  Dataset access conservatively owner-only; current shared-reader ACL integration deferred.
  No real owner grants/snapshots were provided:private live verification remains unavailable.
- ADR-054: Cache whole-file proof requires immutable manifest digest/entries, matching
  artifact sizes and fresh trusted full inventory/session/worker/cache epoch. Coverage
  is advisory recorded evidence, never scheduler eligibility. No real chunk map/hit/miss
  source:NOT_INSTRUMENTED, never partial verified_bytes extrapolation or layer sums.
- ADR-055: Parse only supported bounded summary/timing/epoch-log formats at explicitly
  published owner/job-bound artifact paths, never storage_path from a DB. Final summaries
  are not history; timestamp/attempt absent remains null. Reference epoch-log history
  has epoch/order only, no invented timestamps or attempt joins. Synchronization and
  throughput not recorded ->NOT_INSTRUMENTED. Checkpoint copy/commit !=trainer restore.
- ADR-056: Scheduler diagnostics are opt-in in-memory/global snapshots without durable
  job identity/timestamp. Do not reconstruct decisions from allocations, queue reasons
  or rerunning selectors. Owner history/reasons NOT_INSTRUMENTED until safely persisted
  job-bound records exist. Document future instrumentation; do not add it to main project.

Phase9 verification follow-up2026-11-21: query temp_store explicitly MEMORY, giant numeric
values rejected without overflow, source identity/duplicate/size contradictions fail closed,
and zero-size object completeness requires verified presence. 211Python full regression,
final41application,114frontend and77module build PASS. Source-format fixtures verify the
implementation only; no authorized real snapshots/grants supplied, so private production
verification NOT RUN/default closed. Original482hashes unchanged; monitoring SQLitev3 unchanged.
No new application UI/report integration; preserve synthetic protocols and separate actual
snapshot shapes rather than fabricate fields needed by old replay contracts. STOP after9.


## Phase10 final hardening assignment — 2026-11-29 (Asia/Dhaka)

- ADR-057: Explicit Phase10 authorizes final testing, bounded performance measurements,
  security fixes and integration-readiness documentation, not original website changes,
  real deployment or silently completing missing Phase6 UI. Test all original10 plus3
  added top-level routes; label placeholder/backend-only/live-unverified readiness honestly.
- ADR-058: Restrict accepted HTTP Host to localhost/loopback as well as bind; do not trust
  arbitrary forwarded hosts/origins or relax frame-ancestors/CORS for a hypothetical embed.
  Future proxy/base-path/identity integration remains a separate explicit assignment.
- ADR-059: Avoid immediate write locks for observation-only monitoring GET transactions;
  enforce query_only for read projections. Preserve existing schema/checksum contracts.
  Skip live executor creation when all configured sources are before next_poll; preserve
  per-source deadlines/backoff/history gaps. No increased polling or new collector.
- ADR-060: Measure only independent owned processes, local sampler and source-format/
  loopback fixtures; Pi overhead and private production auth remain NOT RUN unless actual
  evidence is obtained without deployment. Bounded live120point history is volatile;
  persistent experiment/alert/simulator history has no automatic pruning. Document safe
  monitoring-only backup/restore and future retention rather than deleting records.

- ADR-061 /2026-11-29: Measured24h demo NFS history is1.91MB uncompressed. Add negotiated
  gzip only to successful bounded synthetic general/NFS history payloads >=64KiB;
  never compress auth/private actual-record responses. Preserve decoded schema/reset gaps,
  honor gzip;q=0, Vary:Accept-Encoding. Measure wire reduction, not fabricated Pi savings.
  Raw Host validation supports bracketed IPv6 because installed trusted-host matching
  splits IPv6 references; ignore forwarded host, keep localhost/loopback/configured bind.

- ADR-062 /2026-11-29: Browser inspection of24h NFS charts found9212DOM nodes with
  all six accessible tables mounted while collapsed. Mount table rows only on disclosure
  expansion, preserving keyboard/data-table accessibility and full chart samples/gaps.
  Verify before/after node counts and interaction tests; do not claim FPS from automation.

- ADR-063 /2026-11-29: Consistent backup CLI accepts only recognized own monitoring
  schema3under var, creates a new0600image, refuses overwrite/hardlinked/original sources;
  backup includes persisted records only, never volatile history/source snapshots/keys.
  Restore validation uses a new copy/path, preserving original monitor records/backups.

Phase10 final verification2026-11-29:236Python+115frontend PASS,77module build PASS,
all13browser routes and desktop/mobile/live-unavailable/hybrid checks PASS.25newhardening
checks cover interrupted Phase6 backend but do not complete its UI.482original hashes
unchanged;8new+32modified monitoring files vs session baseline (Phase9 dirty work preserved).
Phase10 COMPLETE_VERIFIED for scoped hardening/review; no product-wide/full-hardware or
integration approval. Pi overhead/private sources NOT RUN; STOP. No commit/push.


## Explicit Phase6 completion assignment — 2026-11-29 (Asia/Dhaka)

- ADR-064: User explicitly resumes whole Phase6 after final review. Complete /recovery
  and /power as a shared functional recovery/power demo workspace; add /alerts for full
  rule/evaluation/filter/ack/history/local-notification UI. Other placeholders unchanged.
  Preserve all completed later phases and highest capabilities phase10; stop after Phase6.
- ADR-065: Existing demo-admin/CSRF and SQLitev3 operations are reused, no migration or
  real command/collector/integration. Simulation only in demo; live/hybrid render explicit
  disabled controls without fetching simulated operations. Real electrical state unknown,
  actual ESP32 unavailable; heartbeat/agent/demo power remain separate.
- ADR-066: Backend supplies scenario/action catalogs. All alert observations remain server
  deterministic on an explicit +10s clock, not frontend metrics or wall-time autoevaluation.
  Alert notifications are a monitoring-local history/inbox only. No external delivery,
  browser notification permissions, email/webhook or MQTT. Reuse request IDs for uncertain
  action retry; configuration uses revisions and conflict feedback; role changes clear data.


Resumed Phase6 verification2026-11-29:250Python+140frontend PASS (390total),83module
build/typecheck PASS,14new backend cases/24new UI cases+new route. Real HTTP eval/ack/
restart persistence and desktop/mobile browser workflows PASS; all6live/hybrid operation
routes disabled, student boundary preserved. No schema/dependency/collector/real transport
or original integration added. Highest phase10 retained; recovery_ui/alert_ui nowtrue.
Phase6 COMPLETE_VERIFIED; earlier incomplete references historical. STOP after Phase6.

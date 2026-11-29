# Roadmap — Phases 0 through 10

Updated:2026-11-29, Asia/Dhaka. Phases0–5 COMPLETE_VERIFIED; Phase6 COMPLETE_VERIFIED (resumed completion); Phase7 COMPLETE_VERIFIED; Phase8 COMPLETE_VERIFIED (hardware checks separately PENDING); Phase9 COMPLETE_VERIFIED (implementation/fixture acceptance); Phase10 COMPLETE_VERIFIED (scoped final hardening/review).
This is a plan, not permission to start another phase. Stop after each authorized
phase. Existing project remains read-only throughout; deployment/integration is
outside scope even at Phase 10. Optional live verification needs explicit approved
sources and must not deploy to Pis or change original services/databases.

Status vocabulary: `NOT_STARTED`, `IN_PROGRESS`, `BLOCKED`, `COMPLETE_VERIFIED`.
Only tested acceptance criteria permit COMPLETE_VERIFIED. Update this roadmap and
the current phase handover at every session end, including incomplete sessions.
2026-11-18 Phase 1 assignment explicitly expands the original scaffold scope
to the responsive shell and ten honest placeholder routes (ADR-017). Other phase
scopes remain unchanged except the explicit Phase 3 NFS and Phase 4 Cache Explorer
assignments (ADR-025–032). Both remain demo-only; no live adapter is authorized.

## Phase 0 — Inspect and establish persistent memory — COMPLETE_VERIFIED

Dependencies: repository read access and user scope.

- [x] Inspect source/configuration for layout, stack, worker interfaces, jobs,
  scheduling, cache/NFS, roles, metrics/checkpoints and ESP32 status.
- [x] Separate verified source from historical reports, assumptions and unknowns.
- [x] Create AGENTS and all nine required documentation files.
- [x] Define isolation, port 8091, offline demo/live, provenance and role boundaries.
- [x] Record completion in `handovers/phase-00.md`; validate documentation/isolation.

Acceptance: all required Markdown files exist and cross-references resolve;
HANDOFF <=150 lines; only monitoring-lab files added; original source unchanged;
no UI/collector/backend implementation, external calls, deployments or commits.
Result: PASS for documentation/static isolation checks. Runtime intentionally untested.

## Phase 1 — Independent project foundation — COMPLETE_VERIFIED

Dependencies: Phase 0; explicit user request to begin Phase 1.

- [x] Scaffold independent Python/React/TypeScript/Vite dependencies and lockfiles.
- [x] Serve Flask factory/Waitress API and built frontend on loopback port 8091.
- [x] Initialize isolated, mode-specific SQLite with version/checksum validation.
- [x] Implement health/capabilities and consistent versioned JSON errors.
- [x] Build branded responsive shell, collapsible navigation, mode indicator,
  loading/error/retry, React routing and ten honest placeholder pages.
- [x] Supply .env.example, local ignores, start/stop scripts and independent README.
- [x] Test build, API, routing, database, offline isolation and process lifecycle.
- [x] Finish documentation checks and final source-isolation audit.

Acceptance: built app starts without original website/Pis at 127.0.0.1:8091;
configurable loopback port works; all ten browser routes and deep links work;
every feature page explicitly says Not implemented yet; no fabricated metrics;
health/capabilities/error envelopes and isolated migration tested; safe start/stop
and immediate restart verified; desktop/mobile shell checked. No collector, live
source, authentication or feature page implementation is required or authorized.
Acceptance: PASS — 27 Python tests (including 3 documentation checks), 20 frontend
tests, production build/typecheck, browser checks and 482 original-source hashes
unchanged. Evidence: handovers/phase-01.md. STOP before Phase 2.

## Phase 2 — Cluster and node dashboards (demo) — COMPLETE_VERIFIED

Dependencies: Phase 1; explicit user's revised Phase 2 assignment (ADR-021–024).
The earlier auth-first plan is superseded for this phase; live account provisioning
and trusted real-owner integration remain deferred and cannot expose original data.

- [x] Functional DEMO Cluster Overview: worker/job counts, CPU/RAM/network summaries,
  three worker cards, recent events, time ranges and coherent resource charts.
- [x] Pi Node Inspector: Overview, Resources, Processes, Storage, Network, NFS Mounts,
  Jobs and Logs; selection/deep links, manual/optional auto refresh.
- [x] Deterministic backend replay, namespaced overview/node/latest/history APIs,
  metric provenance/units/times, offline gaps, stale values and missing metrics.
- [x] Reusable metric cards/SVG charts with hover/keyboard tooltips and data tables.
- [x] Minimal demo-only student/admin sessions, CSRF, owner filtering and privileged tabs.
- [x] Browser checks: desktop/mobile, node navigation, role switch, stale/offline/
  missing metric, history range, refresh and deep-link reload.
- [x] Final full regression and documentation/source-isolation acceptance.

Acceptance: dashboards run independently without hardware; no frontend random data;
summary/card/history snapshots agree; offline/missing metrics are not zero-filled;
role boundaries are server-enforced for synthetic data; live data routes return
unavailable. Time bounds/history/navigation/error tests and browser checks pass.
Acceptance PASS: 49 Python tests + 35 frontend tests, build/typecheck and browser
checks; all 482 original source files/status preserved. COMPLETE_VERIFIED.
STOPPED before Phase 3; see handovers/phase-02.md.

## Phase 3 — NFS Storage dashboard — COMPLETE_VERIFIED

Dependencies: Phase 2; explicitly assigned demo-only NFS scope.

- [x] Complete /nfs health, client/server topology, mount table/filtering and worker comparison.
- [x] Six deterministic backend fixtures: healthy, slow server, retry spike,
  unavailable mount, missing RPC and reset/remount.
- [x] READ/WRITE payload, RPC operations, weighted RTT, retries/s and retry fraction charts.
- [x] Namespaced admin-only snapshot/history/schema APIs; no live adapter.
- [x] Collector protocol and validated per-mount counters; unsigned decimal JSON
  counters, reset/missing/gap handling, actual elapsed windows and partial coverage.
- [x] Historical ranges, manual refresh, URL filters, tooltips/units/data tables,
  loading/error/empty states and responsive layout.
- [x] Counter/schema/API/permission tests, frontend transformation/filter/failure tests,
  production build and desktop/mobile browser verification.
- [x] Finish documentation acceptance, final full regression and source/status audit.

Acceptance: offline standalone demo on 8091; all requested NFS views/scenarios work;
counter semantics and scope/reset/coverage rules tested; no Ethernet-as-NFS, null-to-zero,
direct server health claim or live access. Admin boundary, history/chart/table tests,
build, startup and browser checks pass. Acceptance PASS: 74 Python +49 frontend tests,
production build/typecheck, desktop/mobile checks and documentation acceptance.
All 482 original source hashes and pre-existing Git status unchanged; 13 new +19
modified files only within monitoring-lab. Current evidence: handovers/phase-03.md.
STOP before Phase 4; roadmap dependencies do not authorize live enablement.

## Phase 4 — Cache Explorer (demo) — COMPLETE_VERIFIED

Dependencies: Phase 3; explicit user's Cache Explorer assignment (ADR-030–032).
This supersedes planned live worker resources; live adapters remain deferred.

- [x] Application Dataset Cache list/detail, cached workers, coverage/locality matrix.
- [x] Verified whole-file/chunk coverage, missing metadata and unavailable registry.
- [x] Deduplicated logical utilization, worker storage, hit/miss when supported,
  eviction history, local/remote demand and explicitly estimated savings.
- [x] Separate Linux FS-Cache statistics and NFS provenance, no layer double counting.
- [x] CacheRegistryAdapter protocol, deterministic fixtures and admin-only APIs.
- [x] Automated/build/startup/browser tests and updated documentation/isolation audit.

Acceptance: 502 MB demo gives pi01=502 MB, pi02=500 MB, pi03=0 with proven file or
chunk metadata; unknown evidence never becomes guessed partial coverage. Overlaps,
aliases and shared datasets do not duplicate logical cache usage. Registry failure,
eviction, FS-Cache missing statistics and roles tested. Standalone offline demo
passes build/regression/browser checks; original project unchanged.
Acceptance PASS: 93 Python +64 frontend tests (157 total), production build/typecheck,
real HTTP startup/cache/deep-link/lifecycle tests and desktop/mobile browser checks.
Documentation acceptance PASS; all 482 original source hashes/pre-existing Git status
preserved. 13 new +18 modified files only inside monitoring-lab. See handovers/phase-04.md.
STOP before Phase 5; no live work started.

## Phase 5 — Jobs & Training and Scheduler Decisions (demo) — COMPLETE_VERIFIED

Dependencies: Phase 4; explicit demo analytics assignment (ADR-033–036).
Live adapters and real job/decision inspection remain unimplemented.

- [x] Owner-scoped jobs/filter/allocation/detail, progress and epoch/step/loss/accuracy/throughput history.
- [x] Attempt/rank mapping, instrumented rank metrics and unavailable DDP synchronization telemetry.
- [x] Checkpoint/recovery timelines and bounded training log viewer.
- [x] Admin scheduler history, recorded candidates/selection/constraints/cache estimates/reasons.
- [x] JobMonitoringAdapter and SchedulerDecisionAdapter protocols; deterministic single/DDP fixtures.
- [x] Missing information/owner/rank/timeline tests, startup/build/browser checks and documentation audit.

Acceptance: standalone demo with single-worker and3-worker DDP jobs; per-attempt
histories and rank scopes stay distinct, unavailable metrics never zero-filled.
No copied checkpoint becomes a confirmed restore or incomplete group a committed
checkpoint. Missing scheduler reasons stay not recorded. Owner/admin/API boundaries,
filters, details/timelines, build/regression/browser checks pass; original files unchanged.
Acceptance PASS:113 Python +81 frontend tests (194 total), production build/typecheck,
real HTTP startup/job/scheduler/deep-link/database/lifecycle tests, desktop/mobile browser
checks and documentation acceptance. All482 original hashes and pre-existing Git status
preserved;14 new+18 modified files only inside monitoring-lab. See handovers/phase-05.md.
STOP before Phase 6.

## Phase 6 — Recovery & Power / Alerts & Notifications — COMPLETE_VERIFIED

Dependencies: Phase5; explicit user-assigned demo recovery/alert scope (ADR-037–040).
Planned live cache/NFS observation work remains deferred, not authorized by this phase.

- [x] Recovery connectivity/agent/ESP32/power distinctions, events/attempts/checkpoints/migrations.
- [x] Clearly SIMULATED local actions, idempotency, CSRF/admin policy; hard-disabled live controls.
- [x] Eight alert types, configurable thresholds/duration/hysteresis, persistence and deduplication.
- [x] Active/resolved/acknowledged state, filters/history and local notifications.
- [x] Safe monitoring-only v1-to-v2 migration, baseline regression and source isolation.
- [x] Backend/UI/startup/browser checks and mandatory tracking/handover updates.

Acceptance: no heartbeat implies electrical state; no real power/ESP32 command path.
Warning/critical/offline/dedup/duration/hysteresis/ack/restart/config tests pass;
simulator actions modify only own DB and live controls reject without any command/DB mutation.
Demo works independently on8091; documentation/browser/regression pass. STOP after this resumed Phase6 assignment; later phases already completed.


Resumed completion2026-11-29: functional /recovery,/power and /alerts, eight-rule editor,
scenario evaluator, filters,acknowledgment,local history and safe action retries.250Python+
140frontend tests PASS,83module build PASS, desktop/mobile browser and all6live/hybrid
route/control checks PASS. No migration/dependency/real transport; only monitor files.
Original482hashes preserved. Full current evidence:handovers/phase-06.md. Earlier Phase7–10
references to incomplete Phase6 are historical, superseded by this explicit assignment.

## Phase 7 — Experiments and Reports — COMPLETE_VERIFIED

Dependencies: Phases0–5; existing Phase6 backend/schema only (Phase6 UI remains IN_PROGRESS).
The explicit assignment supersedes planned retention; no telemetry pruning is implemented.

- [x] Owner-scoped persistent experiment records, strict CSV/JSON imports and exports.
- [x] Four strategies, immutable dataset/workload/protocol/network metadata and units.
- [x] Deterministic backend fixtures separate from user-reported, unverified inputs.
- [x] Bar/line charts, tables, multi-run counts/means/sample SD and valid improvements.
- [x] Seven report types with SIMULATED watermark and authorized CSV/JSON downloads.
- [x] Full automated/build/startup/browser/docs/isolation acceptance.

Acceptance: imports validate atomically with bounded files/rows, owner/CSRF/live boundaries
hold, exports preserve units/origin/nulls, incompatible or incomplete comparisons have no
improvement claims. All demo reports SIMULATED; no fabricated actual results. SQLite v1/v2
upgrades/idempotence tested, standalone demo works without Pis, source hashes unchanged.
Acceptance PASS:141Python+98frontend tests (239 total), build/typecheck73modules,
real HTTP startup/report exports/routing/database/lifecycle and desktop/mobile checks.
482 original source hashes and pre-existing Git status preserved;18 new+22 modified
monitoring files. See handovers/phase-07.md. STOP after Phase7; Phase6 remains explicitly
incomplete, Phases8–10 NOT_STARTED.

## Phase 8 — Live Node and NFS Monitoring — COMPLETE_VERIFIED

Dependencies: Phases0–5/7; separate explicit Phase8 assignment (ADR-045–050).
Replaces planned ESP32 observation. Phase6 remains incomplete; no power integration.

- [x] Inspect actual agent health/resources and NFS config without original edits.
- [x] Read-only adapters, bounded allowlisted GETs, token auth and collector health.
- [x] Optional Linux sidecar with per-core/RAM/swap/thermal/uptime/disk/NIC/NFS counters.
- [x] Counter resets/missing baselines, monotonic deltas and per-mount/RPC scope.
- [x] Separate demo/live/hybrid behavior and actual-source UI.
- [x] Complete regression/build/browser/startup, installation docs and isolation audit.
- [x] Record real-source verification versus explicit PENDING hardware checks.

Acceptance: default demo makes no connections. Actual data has source/time/quality,
no simulated fallback; tokens and role boundaries isolate actual infrastructure.
Mock/kernel/loopback tests validate read-only transport/parser/reset/outage behavior.
Live hardware verification may remain PENDING per explicit user exception if absent;
never claim successful Pi/NFS tests without evidence. No installs, agent restart, NFS
configuration changes or job interruptions.
Implementation acceptance PASS:170Python+113frontend tests(283total), build77modules,
real HTTP live/hybrid startup and desktop/mobile actual-source browser checks. pi01
health/resources/normalized adapter PASS. Pi02/Pi03 checked addresses failed; all Pi
sidecar/NFS verification PENDING, as allowed by user exception.23new+24modified files
inside monitoring-lab;482original hashes/status preserved. STOP after Phase8.

## Phase 9 — Live Application Data Adapters — COMPLETE_VERIFIED

Dependencies: Phase1 independent foundation; Phase4/5 demo contracts and Phase8 mode boundaries.
Explicit assignment supersedes the earlier generic hardening plan (ADR-051).

- [x] Inspect original registry/datasets/job/summary/checkpoint/recovery/scheduler sources read-only.
- [x] Implement bounded read-only snapshots, owner authorization and actual data APIs.
- [x] Test unavailable/partial/missing/update/disconnection/stale/demo separation cases.
- [x] Document unavailable instrumentation and operator provisioning; finish isolation audit.
- [x] Update permanent documentation and Phase09 handover, record exact test outcomes.

Acceptance: supported actual-record projections work on representative source-format fixtures;
private endpoints default closed; unavailable metrics use NOT_INSTRUMENTED; no original
mutation, inferred scheduler history or fabricated live results. Actual private source
verification requires authorized operator snapshots/grants; report unrun checks explicitly.

Verification2026-11-21:211Python full regression PASS; final41application tests PASS
following conservative cache validation refinement;114frontend PASS,77module build PASS,
docs/diff audit PASS.482original hashes unchanged,12new+19modified monitoring files only.
No authorized actual application grant/snapshot supplied:private verification NOT RUN,
production endpoints default closed. This verifies implemented acceptance, not production
auth/capture/deployment. No original schema/instrumentation/integration change. Phase6
remains IN_PROGRESS; STOP after9. Full evidence:handovers/phase-09.md.

## Phase 10 — Final hardening and integration readiness — COMPLETE_VERIFIED

Dependencies:Phase9; explicit Phase10 assignment. No permission to integrate original website.
Phase6 remains IN_PROGRESS; final review does not retroactively complete feature UI/hardware.

- [x] Review all phase handovers/source and test original10plus3added monitoring routes.
- [x] Verify standalone/offline demo, unavailable-node live, separate hybrid and API schemas.
- [x] Exercise DB persistence/history/stale/failures/NFS resets/cache limits/job/alerts/exports.
- [x] Inspect/measure CPU/RAM/DB/retention/polling/payloads/local sampler/chart responsiveness.
- [x] Improve clear costs:read locks,due-only threads,synthetic history gzip,lazy chart tables.
- [x] Verify auth/owner/CSRF/Host/collector-token/filesystem/no-command/disabled-power boundaries.
- [x] Create INTEGRATION_GUIDE,DEPLOYMENT,TEST_RESULTS,LIMITATIONS with feature readiness table.
- [x] Verify monitoring-only backup/reopen; document volatile history and future integration rollback.
- [x] Update all permanent memory,Phase10 handover and source/status audit; STOP.

Acceptance:all scoped final-testing gates in TEST_RESULTS pass, including truthful placeholder/
permission states, not a claim every feature is complete. Performance limitations and unrun
Pi/private/SSO/prefix/deployment checks explicit. Original source/state unchanged; no automatic
commit/push/integration. Functional missing Phase6 UI is outside this final hardening assignment.

Verification2026-11-29:236Python+115frontend PASS (351automated), build77modules PASS,
all13browser routes/desktop/mobile/demo/live/hybrid checks PASS. Local measurements and
backup CLI/restored read PASS;482original hashes unchanged,8new+32modified monitoring files
relative to preexisting Phase9 dirty baseline. Integration remains future-only and disabled;
Phase6 incomplete and hardware/private checks pending. Full evidence:handovers/phase-10.md.

## Authorized checkpoint follow-up — 2026-11-29

Earlier Phase6 gap statements above are historical; its resumed COMPLETE_VERIFIED entry
and current HANDOFF take precedence. User authorized committing/pushing accumulated
monitoring-only Phase9/10/6 work. No phase scope/status/API/database changes. Documentation
suite3PASS in this Git-only session; previous full validation retained. No integration.

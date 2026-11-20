# Phase 03 — NFS Storage dashboard

Session date: 2026-11-19 (Asia/Dhaka). User scope: complete demo-only NFS monitoring;
collector interface without any live Pi connection. Phases 0–2 preserved.

## Phase objective

Replace only /nfs with a functional standalone NFS dashboard, backend counter schemas,
admin APIs, deterministic scenarios, correct delta semantics and tests. STOP after Phase 3.

## Completion status

COMPLETE_VERIFIED. All acceptance criteria passed: automated regression, production
build, desktop/mobile browser checks, documentation acceptance and source audit.
Phases 4–10 NOT_STARTED; no live integration begun.

## Features implemented

- NFS health from selected client observations; explicit server metadata-only distinction.
- Mounted filesystem table, worker/mount/state filters, interactive client/mount topology,
  worker comparison, historical ranges and manual refresh; URL-backed deep links.
- Six shared metric cards/charts: READ/WRITE payload, completed RPC operations, weighted
  RTT, retransmissions/s and extra/all transmission percentage. Units/tooltips/sliders/
  accessible tables, loading/error/retry, empty selections and missing/reset gaps.
- Backend NfsMount/NfsSample schema, NfsCollector structural protocol, pure counter
  delta/weighted aggregation, deterministic DemoNfsCollector and bounded admin GET APIs.
- Healthy, slow-server, retry-spike, unavailable-mount, missing-RPC and reset/remount
  scenarios. Three readonly inputs plus synthetic writable scratch; no actual file I/O.
- Nullable unsigned64 cumulative counters encoded as decimal strings; actual elapsed
  windows, fractional timestamps, scope/namespace/source/epoch validation, reset handling,
  per-metric coverage and scenario-specific lineage. No Ethernet-as-NFS data.
- Server counters remain Not measured. The NFS replay is explicitly independent of
  resource replay and cannot establish worker/server reachability or physical health.

## Files created/modified

All paths below are relative to monitoring-lab. Full source changes remain uncommitted.

Created (13):

- backend/monitoring/nfs_schema.py
- backend/monitoring/nfs_counters.py
- backend/monitoring/nfs_demo.py
- backend/monitoring/nfs_views.py
- backend/monitoring/nfs_api.py
- frontend/src/nfs/types.ts
- frontend/src/nfs/useNfs.ts
- frontend/src/nfs/NfsTopology.tsx
- frontend/src/nfs/NfsPage.tsx
- frontend/src/nfs/nfs.css
- frontend/src/nfs/Nfs.test.tsx
- tests/test_nfs.py
- docs/handovers/phase-03.md

Modified (19):

- AGENTS.md
- README.md
- backend/monitoring/__init__.py
- backend/monitoring/api.py
- frontend/src/App.tsx
- frontend/src/api.ts
- frontend/src/dashboard/HistoryChart.tsx
- frontend/src/dashboard/MetricCard.tsx
- tests/test_foundation.py
- tests/test_documentation.py
- tests/test_service.py
- docs/PROJECT_CONTEXT.md
- docs/ARCHITECTURE.md
- docs/ROADMAP.md
- docs/STATUS.md
- docs/DECISIONS.md
- docs/API_CONTRACT.md
- docs/METRICS_CATALOG.md
- docs/HANDOFF.md

Ignored generated files only inside monitoring-lab:frontend/dist, var/demo DB/session
state, var/tests disposable fixtures, var/monitoring.log, run record and browser captures
var/phase-03/nfs-desktop.png, nfs-mobile.png, nfs-mobile-mounts.png, nfs-mobile-charts.png.
No dependency manifests/lockfiles changed; historical handovers remain unchanged.

## API changes

Additive v1 demo-admin GET /admin/nfs, /admin/nfs/history, /admin/nfs/schema.
Anonymous401, student403 ADMIN_REQUIRED, live503 SOURCE_UNAVAILABLE before collection.
Capabilities.phase=3 and demo-only nfs_dashboard flag. Existing cluster/node/general
history contracts remain intact; generic metrics reject NFS scopes/names.

Snapshot supplies per-mount counters/derived metrics, covered summary, worker
comparison and client/server topology. History has6series, exact timestamps/window,
selection coverage and quality flags;<=24h/1000points/series, step5–3600s. Schema
lists nullable raw counters and units. API_CONTRACT documents all parameters/shapes,
semantics and limits. No live NFS parser/route, arbitrary source or mutation endpoint.

## Database changes

None. Monitoring schema v1 and existing mode-separated DB initialization are unchanged.
Demo counters/history are generated, not persisted. No original database opened/migrated.

## Tested commands and outcomes

From monitoring-lab, host runtime environment:

```bash
export PATH="/home/rana/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin:$PATH"
export PNPM_BIN=/home/rana/.cache/codex-runtimes/codex-primary-runtime/dependencies/bin/fallback/pnpm
"$PNPM_BIN" --dir frontend build
"$PNPM_BIN" --dir frontend test
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m unittest discover -s tests -v
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m unittest discover -s tests -p test_nfs.py -v
PYTHONDONTWRITEBYTECODE=1 ./start_demo.sh --no-build
./stop_monitoring.sh
```

- Baseline before implementation:49 Python +35 frontend PASS.
- Initial NFS test run: 14/24 passed; all 10 API tests failed during setup due to
  the shared Flask history endpoint name collision. Unique endpoint names fixed it.
  The expanded final NFS suite passes 25/25.
- NFS backend:25 PASS. Tests cover elapsed deltas/units, first baseline, idle counters,
  explicit/implicit resets, unavailable/reconnect, missing/local counter dependencies,
  time/gap/scope identity, invalid retry relationships, weighted aggregation/coverage,
  unsigned64 schema, deterministic scenarios, RPC/payload distinction, mount filters,
  history coherence/null gaps, fractional timestamps/lineage, role/live denial, bounds,
  protocol-only/no outbound network or database reads during NFS requests.
- Frontend:49 PASS (14 new NFS tests). Transformation preserves timestamps/nulls and
  rejects wrong units/origins/sources/non-finite samples; RTT scale/units, admin boundary,
  table/topology selection/empty state, failures, ranges/refresh, reset tooltips, loading,
  errors/retry and mismatched snapshot/history rejection covered.
- Build/typecheck PASS:56 modules, no new dependencies.
- First full Python run:72/74 passed. Failures: old Phase 2 doc assertion and host Node
  missing from PATH during startup/build. Test assertion updated; documented PATH restored.
  Final rerun: **74 Python PASS**, including normal build/start, NFS real HTTP outage
  projection/admin switch, all ten deep links, duplicate launch/restart, configured port,
  occupied listener safety, database/API/auth/counter and documentation checks.
  Final frontend rerun: **49 PASS**. Total **123 automated tests PASS**.
- Browser PASS:1280x900 desktop and390x844 mobile. Four mounts/six charts; student withheld,
  explicit admin switch; slow RTT~250ms, pi02 retry fraction~41%, RPC-null with positive
  payload, pi03 unavailable/null, scratch reset gap and121-sample hour history/data table,
  deep-link reload, mobile worker filter/refresh and keyboard tooltip with MiB/s.
  Page horizontal overflow absent (desktop1265<=1280, mobile375<=390); mount table
  independently scrolls830px content in301px mobile container. Browser error logs empty.
- Local preview start/stop PASS; temporary tab closed and viewport reset.
- Documentation PASS: required fields/files, local links, JSON examples, phase scope
  and HANDOFF <=150 lines. Original-source/status audit PASS:482 files unchanged.
  Exactly13 new +19 modified files, all inside monitoring-lab. No preview PID record remains.

Resolved during implementation: shared Flask endpoint name collision fixed with unique
NFS function names; fractional timestamp/scenario lineage corrected; old phase assertion
updated. No unresolved application failure in targeted or browser checks.

## Known issues

No unresolved failing check. All final acceptance checks passed.
Linux /proc lifecycle and host Node/pnpm PATH requirement remain documented.
NFS incidents are window-relative generated replay; no persistent event/metric retention.
NFS and resource fixtures intentionally differ and are labeled independent.
No live source/server counters/real authentication exists; not part of Phase 3.

## Unverified assumptions

Actual Pi/NFS state, deployed kernel/mountstats format, namespace/epoch identity sources,
RPC transport accounting and live exporter access are unknown. Kernel/nfs-utils references
explain semantics only; they do not establish installed support. No original website/API,
NFS export, writable scratch location or hardware behavior is inferred from demo fixtures.

## Remaining tasks

None for Phase 3. All acceptance criteria verified and persistent documentation updated.
Phases 4–10 remain NOT_STARTED; no additional feature or live integration belongs here.

## Exact next step

STOP and wait for explicit Phase 4 assignment.
Roadmap Phase 4 proposes allowlisted read-only worker resources; this report does not
permit connecting endpoints, installing on Pis or starting any subsequent phase.
Suggested checkpoint: feat(monitoring): add demo NFS storage dashboard.
No commit or push performed.

## Whether original project files changed

None. Final audit: all 482 original file hashes and pre-existing Git status unchanged.
All 13 new +19 modified files and generated state are confined to monitoring-lab.
No original service/database mutation, Pi deployment/connection, mount/probe, SSH or MQTT.

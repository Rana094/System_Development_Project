# Phase 04 — Cache Explorer

Session date: 2026-11-19 (Asia/Dhaka). User-assigned demo cache analytics.

## Phase objective

Complete Application Dataset Cache and Linux FS-Cache Statistics UI, dataset detail,
CacheRegistryAdapter, deterministic evidence fixtures and tested layer/coverage semantics.
Preserve the original project/cache implementation; STOP after Phase 4.

## Completion status

COMPLETE_VERIFIED. All acceptance criteria passed: regression, build/typecheck,
startup/API/routing/database, browser, documentation and original-source isolation checks.
Phases 5–10 NOT_STARTED. Earlier live-resource Phase4 plan superseded by user scope.

## Features implemented

- Searchable dataset list, cached workers, dataset detail/file/chunk evidence, locality
  matrix, worker logical utilization/disk usage, compatible lookup hit/miss/ratio,
  explicit eviction history, local/remote demand and one-full-reuse savings estimates.
- Separate Application Dataset Cache/Linux FS-Cache Statistics modules and NFS link,
  visible layer/source/simulated provenance, no layer addition or physical allocation claim.
- Immutable bounded schemas, CacheRegistryAdapter protocol, demo-only adapter and
  pure evidence calculations. Whole-file digest/size/verification; authoritative
  chunk manifest matching, interval union and alias/shared-content deduplication.
  Null unknowns with separate lower bounds; zero-byte completeness handled separately.
- Fixtures:502MB distribution(pi01=502/pi02=500/pi03=0), verified chunks(version2),
  missing metadata, eviction, registry unavailable, stale inventory. Extra datasets
  exercise chunk overlap, shared aliases and incomplete legacy metadata.
- Admin-only cache snapshot/detail APIs, coherent snapshot times, query bounds;
  live denied before adapter construction. Registry failure retains independent FS-Cache.
- URL-backed navigation/search/worker/modules, refresh, loading/error/retry, empty/unknown
  states, native meter bars and responsive table scrolling; no frontend random coverage.

## Files created/modified

All paths relative to monitoring-lab. Final audit:13 created,18 modified; all confined to monitoring-lab.

Created:

- backend/monitoring/cache_schema.py
- backend/monitoring/cache_coverage.py
- backend/monitoring/cache_demo.py
- backend/monitoring/cache_views.py
- backend/monitoring/cache_api.py
- frontend/src/cache/CachePage.tsx
- frontend/src/cache/useCache.ts
- frontend/src/cache/types.ts
- frontend/src/cache/cache.css
- frontend/src/cache/Cache.test.tsx
- frontend/src/cache/cache-test-fixtures.json
- tests/test_cache.py
- docs/handovers/phase-04.md

Modified:

- AGENTS.md
- README.md
- backend/monitoring/__init__.py
- backend/monitoring/api.py
- frontend/src/App.tsx
- frontend/src/api.ts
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

Ignored generated state:frontend/dist, local monitoring DB/session/log/test state and
var/phase-04/cache-desktop.png, cache-matrix-desktop.png, cache-mobile.png.
No dependency/lockfile or historical handover changes.

## API changes

Additive v1 GET /admin/cache and /admin/cache/datasets/<id>, demo-admin-only.
Capabilities.phase=4 with cache_explorer demo flag; earlier NFS/general contracts preserved.
Anonymous401/student403, live503 before adapter construction. Unknown dataset404;
bad/repeated query400; mutations405. Master unavailable registry200 partial+unavailable,
detail503; missing metadata never becomes empty/zero evidence. Generic metrics reject cache.

API_CONTRACT documents response projections, source/layer identities, bounds, file/chunk
proof requirements, lower bounds, byte/counter semantics and non-additive estimates.
No live registry/FS-Cache parser, source URL, cache-control API or original auth integration.

## Database changes

None. Monitoring SQLite v1 unchanged; demo snapshots/events served, not persisted.
No original database opened, migrated or queried. No original cache code executed/imported.

## Tested commands and outcomes

From monitoring-lab:

```bash
export PATH="/home/rana/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin:$PATH"
export PNPM_BIN=/home/rana/.cache/codex-runtimes/codex-primary-runtime/dependencies/bin/fallback/pnpm
"$PNPM_BIN" --dir frontend build
"$PNPM_BIN" --dir frontend test
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m unittest discover -s tests -v
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m unittest discover -s tests -p test_cache.py -v
PYTHONDONTWRITEBYTECODE=1 ./start_demo.sh --no-build
./stop_monitoring.sh
```

- Baseline before edits:74 Python +49 frontend PASS.
- Cache backend:19 PASS. Distribution/local-remote estimates; exact file proofs;
  chunk manifest parent/digest/range/time; duplicate/overlap union; whole-file dominance;
  unsupported claimed partial bytes; missing manifest metadata; aliases/shared usage;
  zero-byte objects/empty manifests; stale/untrusted/future/incomplete inventory;
  eviction; compatible lookup denominators; schema bounds; frozen frontend/backend
  response contracts; admin/live/query/method/no-network/no-source-DB checks.
- Frontend:64 PASS (15 new). Roles, matrix/file/chunk navigation/deep-link queries,
  missing evidence, search, eviction, dedup usage, registry failure/FS-Cache separation,
  refresh/scenario changes, loading/errors/retry, unknown dataset, snapshot mismatch,
  decimal MB/missing values and layer guard checks.
- Initial frontend run:63/64 passed; inherited node badge said Online · stale for
  inventory. Corrected to Stale inventory; rerun64/64 PASS. No remaining targeted failure.
- Production build/typecheck PASS:60 modules, no new dependency installation.
- Browser PASS:1280x900 desktop,390x844 mobile. Student/admin switch,502/500/0 matrix,
  search, pi02 whole-file detail, verified500MB chunk, matching reload, metadata-unknown
  ratios/estimates, eviction event/current coverage, registry outage with independent
  FS-Cache counters, mobile pi03 selection/refresh/menu and separate-layer statuses.
  No page overflow(desktop1265<=1280,mobile375<=390); mobile distribution table378px
  inside301px scroll container. Browser error logs empty. Preview stopped, viewport
  reset, temporary tab closed. One mobile FS-Cache screenshot had incomplete tool
  capture; DOM/responsive checks passed; only valid captures listed above are evidence.
- Final full Python regression: **93 PASS** (19 cache +25 NFS +22 demo +20 foundation
  +4 real HTTP/lifecycle +3 documentation). Normal build/start, cache distribution API,
  verified-chunk detail, all page/deep links, database initialization, configured port,
  duplicate start/restart and safe stopping pass. Final frontend rerun:**64 PASS**.
  **157 automated tests PASS**; production build/typecheck PASS.
- Documentation acceptance PASS: required files/headings/links/JSON, phase statuses,
  HANDOFF <=150 lines. Audit PASS:all482 original source hashes and pre-existing Git
  status unchanged; exactly13 new+18 modified files under monitoring-lab. Preview stopped.

Source inspection: original cache_registry_schema.py, cache_coverage.py,
dataset_manifests.py, worker_cache.py, cache_eviction.py and controller/admin_storage_view.py
read only. Whole-file verified inventory source confirmed; no verified chunk/FS-Cache
export contract found. Kernel documentation researched for statistics semantics,
not deployment support; reference in METRICS_CATALOG/API_CONTRACT.

## Known issues

No unresolved failing check. All final acceptance checks passed.
All metrics are simulated; no live adapter/parser, original source access or real auth.
Logical bytes differ from physical allocation; savings assumes one full reuse and
cannot be added across overlapping datasets/layers. FS-Cache hits/misses are unavailable.
Linux /proc lifecycle and documented host runtime PATH remain requirements.

## Unverified assumptions

Actual registry deployment/trust/schema/freshness, kernel/configuration/FS-Cache support,
chunk-manifest authority and capture access remain unverified. Original CACHE_REMOVED
alone cannot prove eviction cause. Synthetic request counts are not existing measured
cache hit counters. Demo chunk capability does not imply original chunk caching support.

## Remaining tasks

None for Phase 4. All acceptance criteria tested and documentation updated.
Phases 5–10 NOT_STARTED; no further feature or live implementation belongs here.

## Exact next step

STOP; wait for explicit Phase 5 assignment. Future roadmap is a plan, not authorization for live reads/integration.
Suggested checkpoint: feat(monitoring): add evidence-based demo cache explorer.
No commit or push performed.

## Whether original project files changed

None. Final audit:482 original hashes unchanged, pre-existing Git status preserved.
All13 new+18 modified files and generated state confined to monitoring-lab; original
implementation read only. No Pi deployment,
SSH/NFS/procfs/cache-payload probe, service/database/cache mutation or MQTT.

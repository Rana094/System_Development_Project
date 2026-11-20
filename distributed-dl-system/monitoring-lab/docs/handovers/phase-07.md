# Phase 07 — Experiments and Reports

Session2026-11-20–21, Asia/Dhaka. STOP after Phase7.

## Phase objective

Persistent experiment records/imports, four strategy comparisons and seven report
types with CSV/JSON exports, truthful provenance and owner/admin boundaries.

## Completion status

COMPLETE_VERIFIED. All Phase7 acceptance verified:239 automated tests, build/typecheck,
real startup/API/export/routing/database/lifecycle, desktop/mobile browser and docs/
source-isolation checks. Phases0–5 COMPLETE_VERIFIED; Phase6 IN_PROGRESS;
Phases8–10 NOT_STARTED. No Phase6 UI or next-phase implementation started.

## Features implemented

- /experiments:create immutable monitoring-owned records, raw CSV/JSON imports,
  canonical record exports, provenance/cohort/baseline filters and refresh.
- Dataset ID/version/bytes, workers, cache/network conditions, scheduling strategy,
  workload, comparison protocol, timestamp, preparation/total seconds, transfer bytes,
  group samples/second. Total includes preparation; missing metrics null.
- Twelve deterministic backend SIMULATED runs, three per NFS Only, Manual Transfer,
  Hybrid Cache and Cache-Aware Scheduling. User-reported inputs always unverified,
  separate from simulation. No real result fabricated.
- Bar/line charts, run tables, multi-run means/sample SD/n, valid directional percentage
  improvements with unavailable reasons. Compatible metadata/full coverage/positive
  finite baseline required. Repeated-run x is not elapsed training time or significance.
- /reports:Cluster performance, NFS performance, Cache efficiency, Job execution,
  Fault recovery, Experiment comparison and Alerts. All SIMULATED · DEMO REPORT.
- CSV/JSON downloads preserve units/source/time/quality/input origin/nulls; reversible
  formula escape and fixed attachment names. Optional PDF omitted.
- Server owner filters before counts/comparisons/exports; infrastructure admin-only,
  CSRF writes, atomic bounded imports, duplicate409, live503 before DB/source reads.
- Responsive UI, shared filters/request/download components, loading/error/retry.
  No dependency added. Prior incomplete Phase6 modules preserved/documented.

## Files created/modified

All relative to monitoring-lab.18 created,22 modified,0 removed.

Created:

- backend/monitoring/experiment_api.py
- backend/monitoring/experiment_schema.py
- backend/monitoring/experiments.py
- backend/monitoring/reports.py
- docs/handovers/phase-06.md
- docs/handovers/phase-07.md
- examples/experiment-template.csv
- examples/experiment-template.json
- frontend/src/research/ComparisonCharts.tsx
- frontend/src/research/ExperimentForm.tsx
- frontend/src/research/ExperimentsPage.tsx
- frontend/src/research/ReportsPage.tsx
- frontend/src/research/Research.test.tsx
- frontend/src/research/research-test-fixtures.json
- frontend/src/research/research.css
- frontend/src/research/shared.tsx
- frontend/src/research/types.ts
- tests/test_experiments.py

Modified:

- .gitignore
- AGENTS.md
- README.md
- backend/monitoring/__init__.py
- backend/monitoring/api.py
- backend/monitoring/database.py
- docs/API_CONTRACT.md
- docs/ARCHITECTURE.md
- docs/DECISIONS.md
- docs/HANDOFF.md
- docs/METRICS_CATALOG.md
- docs/PROJECT_CONTEXT.md
- docs/ROADMAP.md
- docs/STATUS.md
- frontend/src/App.tsx
- frontend/src/api.ts
- frontend/src/dashboard/DemoSession.tsx
- frontend/src/routes.ts
- tests/test_demo_dashboards.py
- tests/test_documentation.py
- tests/test_foundation.py
- tests/test_service.py

Prior Phase6 backend modules were pre-existing, not counted as this session's additions.
Ignored artifacts:build/test caches, own DB/session state, var/phase7-python.log,
var/phase7-frontend.log and var/phase-07/ evidence. Own .gitignore unignores the CSV
template despite the parent's *.csv rule; parent .gitignore unchanged.

## API changes

Namespace /api/monitoring/v1:
GET/POST /experiments; POST /experiments/import; GET /experiments/export;
GET /reports; GET /reports/{kind}; GET /reports/{kind}/export.
capabilities.phase7 and demo-only experiments/reports flags. Prior endpoints retained.
Collectors/live_sources/power_control/live_power_controls=false.
Previews/mutations use v1 envelopes; downloads explicit CSV/JSON attachments.
Full fields/bounds/math/provenance/errors/permissions in API_CONTRACT.

## Database changes

Monitoring-only v3 experiments table/index with unique(owner,run_key), canonical
immutable JSON and server ID/owner/create time. Demo seed once; no live seed.
Transactional v1/v2 upgrade preserves checksums and existing alert values. Reopen
idempotent, unknown schema/mode refused, injected failure rolls back.
No original DB opened/migrated/modified; no telemetry retention or pruning.

## Tested commands and outcomes

From monitoring-lab, with host PATH/PNPM_BIN as documented in README/HANDOFF:

- "$PNPM_BIN" --dir frontend build:PASS TypeScript/Vite73modules.
- "$PNPM_BIN" --dir frontend test:98/98PASS, no failures/skips.
- PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m unittest discover -s tests -v:
  141/141PASS, no failures/skips.239 automated tests total.
- Same Python command with -p test_experiments.py -q:28PASS.
- Same Python command with -p test_documentation.py -q:3PASS.
- PYTHONDONTWRITEBYTECODE=1 ./start_demo.sh --no-build:PASS127.0.0.1:8091.
- ./stop_monitoring.sh:PASS owned preview stopped.

Backend28 covers strict imports/UTF-8/types/units/timestamps/size/duplicate JSON keys/
deep nesting, nulls/nonfinite/overflow, CSV formula escape/roundtrip, owner/CSRF/live
boundaries, creation/reopen, atomic batch rollback/duplicates, compatible metadata/
origin/treatment groups, n/SD/means/direction/missing/zero/regression math, all reports/
exports/watermark, unavailable DDP metrics/cache layers, alert/no-data projection,
read-only/no-network, v1/v2 migration preservation/idempotence/rollback, templates
with no result values and unknown-schema refusal.

Frontend15 new research tests plus2 new route cases cover charts/metric selection,
provenance/cohort/baseline, form nullable values/CSRF, CSV/JSON reading/import errors/
size, loading/error/retry, identity clearing, report roles and download snapshot links.
Earlier checks preserved:20foundation,22demo,25NFS,19cache,20job/scheduler,3docs and
4 real HTTP/lifecycle. Service test checks12routes, experiments,7 report previews/
CSV exports, configurable port, safe duplicate/restart/stop/occupied/unrelated PID.

Browser PASS1280x900/390x844:chart control/table values, student2/admin7 report choices,
cache provenance, download links, mobile menu,15input form, empty unverified scope
without simulated fallback. Width1265<=1280 and375<=390; no page overflow. Console
warnings/errors empty. Fixed download contrast and mobile chart label size.
A transient CDP selector timeout was resolved with native AX controls. Screenshot
capture after resize/scroll initially failed/returned partial frame; settled capture
replaced it. No failed screenshot is claimed as evidence. Default student restored,
viewport reset, temporary tab closed; preview stopped.

Evidence:var/phase-07/experiments-desktop.png,experiment-charts-desktop.png,
experiment-charts-mobile.png,reports-desktop.png,reports-mobile.png.
Documentation PASS required fields/files/links/JSON/statuses and HANDOFF<=150lines.
Isolation PASS482original hashes and original Git status unchanged;18new+22modified
monitoring files, no deletions. Audit:var/phase-07/isolation-audit.json.

Earlier failures resolved:

- Baseline frontend81PASS; foundation17PASS/2FAIL/1ERROR due interrupted Phase6
  capabilities/schema mismatch. Version expectations/fixtures corrected; final20PASS.
- Initial backend24PASS/1FAIL:cache byte expectation510MB wrong; source506MB unique
  content. Corrected assertion, final28PASS.
- Initial frontend96PASS/2FAIL:File.text absent in jsdom; use FileReader,98PASS.
- First full regression137PASS/1FAIL:startup TypeScript build caught never[] inference
  in new JSON fixture. Explicit Experiments type fixed; final141PASS/buildPASS.
- No unresolved Phase7 failing check. Hardware/live verification intentionally not run.

## Known issues

Phase6 recovery/alerts UI/full engine acceptance incomplete (phase-06 handover).
Phase7 projects that existing backend only where appropriate; empty alerts do not
prove healthy real workers. No PDF/live collector/real auth/immutable saved reports/
pruning. Exports regenerate current own records; replay anchor fixes metrics only.
Independent replays cannot be joined as one incident; cache layers not additive,
missing DDP ranks remain null and physical fault/power timing unknown.

## Unverified assumptions

Submitted metadata/results are assertions, not verified measurements or experimental
controls. Dataset version not checked against real content. Percentages do not prove
causality/significance or real benchmark performance. No deployed hardware/API probe.

## Remaining tasks

None for Phase7. Optional PDF/live/retention/integration outside acceptance.
Phase6 incomplete work requires a separate explicit assignment.

## Exact next step

STOP after Phase7. User may checkpoint these40files after review.
Suggested commit message:feat(monitoring): add experiments and report exports.
Wait for explicit assignment; no Phase8 or silent Phase6 continuation. No commit/push.

## Whether original project files changed

None.482original source hashes match baseline, no original additions/removals,
pre-existing Git status exactly preserved. All edits confined to monitoring-lab.
No original service/DB mutation, Pi deployment, SSH/NFS/MQTT/power command, real job/
cache/scheduler operation, integration, automatic commit or push.

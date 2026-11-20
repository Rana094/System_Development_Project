# Phase 05 — Jobs & Training / Scheduler Decisions

Session date: 2026-11-19 (Asia/Dhaka). Explicit demo analytics scope; STOP after Phase 5.

## Phase objective

Build owner-scoped jobs/training analytics and admin recorded scheduler views, single
and3-worker DDP demos, observation-only adapter protocols, truthful missing metrics/
reasons and checkpoint/recovery/log evidence. Never modify real jobs or decisions.

## Completion status

COMPLETE_VERIFIED. All acceptance criteria passed: automated regression, production
build/typecheck, real startup/API/routing/DB/lifecycle, browser, documentation and source audit.
Phases 6–10 NOT_STARTED. No live integration begun.

## Features implemented

- Jobs table/status/execution/worker filters, allocation/progress/detail/deep links,
  attempt/rank mapping and five epoch/step/loss/accuracy/throughput cards/charts.
- Bounded log level/rank/attempt/search viewer; checkpoint and recovery timelines.
  Complete committed group versus candidate/copy/restored states remain distinct.
- Six realistic deterministic jobs: resumed single-worker,3-rank DDP, two queued,
  completed and failed. Scenarios for missing instrumentation/decision fields and
  independently unavailable job/scheduler sources. No frontend random data.
- JobMonitoringAdapter and SchedulerDecisionAdapter frozen observation contracts;
  pure processed-sample delta throughput and deterministic demo implementations.
- Coordinator DDP observations labeled, rank2 missing, global throughput requires
  all aligned instrumented ranks; synchronization metrics unavailable.
- Admin scheduler history/filter/detail, recorded candidates/selection/resources/
  application-cache locality/transfer estimates/reasons, explicit not-recorded states.
- Students see only their own jobs/counts/subresources; cross-owner404. Scheduler
  infrastructure admin-only. Live data denied before adapter construction.
- Loading/error/retry, null gaps, URL scope persistence, keyboard chart samples,
  responsive tables/menu and manual refresh. Four other feature routes remain placeholders.

## Files created/modified

All paths relative to monitoring-lab. Final audit:14 new and18 modified, all confined to monitoring-lab.

Created:

- backend/monitoring/job_schema.py
- backend/monitoring/job_demo.py
- backend/monitoring/job_views.py
- backend/monitoring/job_api.py
- frontend/src/analytics/AnalyticsControls.tsx
- frontend/src/analytics/JobsPage.tsx
- frontend/src/analytics/SchedulerPage.tsx
- frontend/src/analytics/types.ts
- frontend/src/analytics/useAnalytics.ts
- frontend/src/analytics/analytics.css
- frontend/src/analytics/Analytics.test.tsx
- frontend/src/analytics/analytics-test-fixtures.json
- tests/test_job_analytics.py
- docs/handovers/phase-05.md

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

Ignored generated files only here:frontend/dist, local test/DB/session/log state,
var/phase-05/jobs-desktop.png, scheduler-desktop.png, jobs-mobile.png,
training-charts-mobile.png, scheduler-mobile.png. Historical handovers/dependency locks unchanged.

## API changes

New v1 GET /jobs and /jobs/<id>, /history, /checkpoints, /events, /logs. Owner/admin
filtering on every route and counts; anonymous401/other-owner404. All routes demo-only.
New admin GET /admin/scheduler/decisions and /<id>; student403, unknown ID404.
Capabilities.phase=5 adds job_analytics/scheduler_decisions. Generic node/cluster history
is unchanged. Invalid/repeated filters/attempt/rank/limits400; mutation methods405.
Job/scheduler source outage503; live503 before adapter creation, no demo fallback live.

Snapshots/time/scope/source/units validated. Throughput requires positive elapsed,
nondecreasing processed-sample counters and complete aligned rank coverage for group.
Recorded scheduler fields remain nullable; no historical reason reconstructed. Estimates
assume full application dataset copy per selected worker; no physical wire/time claim.
API_CONTRACT documents complete bounded shapes, ownership and evidence semantics.

## Database changes

None. Monitoring SQLite v1 unchanged. Replay observations generated, not persisted.
No original DB/log/checkpoint payload opened; no job store/recovery/scheduler helper imported.

## Tested commands and outcomes

From monitoring-lab:

```bash
export PATH="/home/rana/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin:$PATH"
export PNPM_BIN=/home/rana/.cache/codex-runtimes/codex-primary-runtime/dependencies/bin/fallback/pnpm
"$PNPM_BIN" --dir frontend build
"$PNPM_BIN" --dir frontend test
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m unittest discover -s tests -v
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m unittest discover -s tests -p test_job_analytics.py -v
PYTHONDONTWRITEBYTECODE=1 ./start_demo.sh --no-build
./stop_monitoring.sh
```

- Baseline93 Python+64frontend PASS (157 total).
- New backend20 PASS: details/filters/ownership, explicit DDPrank mapping, coordinator
  scope, missing/full rank throughput, counter elapsed/reset/gap/zero cases, attempts,
  checkpoint group validation, copy/restore confirmation, missing instrumentation,
  absent scheduler reasons/candidates, logical transfer assumptions, schema bounds,
  frozen frontend/backend contracts, API permissions/query/method limits and outages.
  Socket/source DB access denied by patches in request tests; live adapter construction denied.
- Initial targeted backend19PASS+1SKIP before UI fixtures existed; fixture generated,
  skip removed; final targeted20/20 passed with no skips. No failed targeted tests.
- Frontend81 PASS (17 new): authorized table/filter/detail, attempt/rank navigation,
  missing/group metrics, committed/candidate checkpoint, recovery unknown fault latency,
  log level/search, queue state, owner switching, request error/retry/loading, snapshot
  rejection, keyboard chart/scope guard, scheduler access/candidates/missing information.
- Production TypeScript/Vite build PASS:66 modules, no dependency installation.
- Browser PASS:1280x900 desktop and390x844 mobile. Student3-job scope/status filter,
  current240-step vs prior100-step attempt,14.84samples/s single throughput, ERROR logs,
  restored/resumed timeline and unknown fault latency; scheduler role boundary/admin
  trace/candidates504MB logical estimate; decision-104 reasons not recorded; DDP mapping
  pi02/pi01/pi03, rank1 throughput22.76samples/s and rank2 unavailable;3/3 committed vs2/3
  candidate, deep-link reload, mobile slider/refresh/menu and scheduler filter/missing trace.
  Page widths1265<=1280 and375<=390; no browser error logs. Preview stopped, viewport reset,
  temporary tab closed. Valid captures listed above; no hardware called.
- Final full Python suite:**113 PASS**, including20 new analytics tests, existing cache/
  NFS/demo/foundation regressions,3 documentation checks and4 real HTTP/lifecycle tests.
  Normal startup verifies RUNNING job filters,3-rank mapping, unavailable group throughput,
  missing scheduler reason, deep links, isolated DB and safe duplicate/restart/stop behavior.
- Final frontend rerun:**81 PASS**; **194 automated tests PASS**, no skips/failures.
  Production build/typecheck PASS,66 modules. Documentation acceptance PASS:required
  files/headings/links/JSON/phase statuses and HANDOFF <=150 lines.
- Original-source/status audit PASS:all482 original hashes and pre-existing Git status
  unchanged. Exactly14 new+18 modified monitoring-only files; no preview PID record.

Verified source inspection: scheduler_metrics.py SelectionDecision optional trace fields,
scheduler.py candidate selection, job_store.py attempt/rank schemas, recovery_view.py
restoration stages and pytorch_job.py workload progress/checkpoint/log examples. These
prove checked-in structure only, not live records or a universal history/metrics API.

## Known issues

No unresolved failing check. All final acceptance checks passed.
Demo windows follow snapshot time, not persistent telemetry/incidents. Real accounts,
source schemas/availability and workload/rank/sync instrumentation are not integrated.
Checkpoint metadata is advisory; no tensor/state payload read or action available.
Linux /proc lifecycle and documented host Node/pnpm PATH remain requirements.

## Unverified assumptions

Actual job metrics, historical scheduler reasons, live capture/export access, trusted
owner mappings and installed workload/schema profiles remain unverified. Arbitrary user
programs may lack structured training metrics. Demo request counts/rank mappings/reasons
are labeled synthetic observations, never claims about actual jobs or decision history.

## Remaining tasks

None for Phase 5. All acceptance criteria tested and persistent documentation updated.
Phases 6–10 remain NOT_STARTED; no additional feature or live work belongs here.

## Exact next step

STOP and wait for explicit Phase 6 assignment.
Suggested checkpoint: feat(monitoring): add demo job and scheduler analytics.
No commit or push performed; roadmap dependencies are not permission for live work.

## Whether original project files changed

None. Final audit:all482 original source hashes and pre-existing Git status unchanged.
All14 new+18 modified files and generated state confined to monitoring-lab. No original job/decision/DB/service/cache modification,
Pi deployment/connection, SSH/NFS/procfs/payload probe, scheduling call or MQTT.

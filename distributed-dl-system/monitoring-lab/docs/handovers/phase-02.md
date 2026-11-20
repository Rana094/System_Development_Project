# Phase 02 — Demo cluster and node dashboards

Session date: 2026-11-18, Asia/Dhaka. Only the user's revised Phase 2 scope is assigned.

## Phase objective

Implement functional DEMO Cluster Overview and Pi Node Inspector with deterministic
backend data, shared cards/charts, history/ranges, node navigation/refresh, explicit
offline/stale/missing states, tooltips/units and errors. No hardware or live source.
ADR-021–024 record the revised phase scope and minimal synthetic role boundary.

## Completion status

COMPLETE_VERIFIED: application/API/UI/browser/build/documentation acceptance and
original-source audit passed. Completed phases: 0–2. Phases 3–10 NOT_STARTED.
STOPPED before Phase 3.

## Features implemented

- Cluster worker/own-or-global job counts, fresh-coverage CPU/RAM/network summaries,
  three worker cards, recent events and time-range controls.
- Inspector eight tabs: Overview, Resources, Processes, Storage, Network, NFS Mounts,
  Jobs, Logs. URL-backed worker/range/tab selection and deep-link refresh.
- Pure backend replay with stable time-indexed formulas and coherent snapshot_at.
  pi01 fresh, pi02 stale 90s/missing thermal, pi03 offline. No frontend randomness.
- Shared metric cards/units and SVG history charts that split null gaps. Hover
  titles, keyboard sample sliders, accessible tables and explicit simulated labels.
- Manual and optional visible-page 15s refresh, loading/error/retry, timeouts,
  request cancellation and data reset on identity changes.
- Namespaced overview/node/latest/history APIs with bounded typed queries and
  deterministic replay. Every metric retains provenance, units, timestamps/status.
- Synthetic student/admin/peer sessions, explicit CSRF-protected identity switching,
  owner-filtered jobs/counts/events, and server-withheld privileged inspector rows.
  Live mode denies all demo data; no real-account integration is claimed.
- Eight unrelated feature pages remain placeholders. No dependencies/collectors added.

## Files created/modified

All paths below are inside monitoring-lab (relative paths):

New:
- backend/monitoring/demo.py
- backend/monitoring/demo_auth.py
- backend/monitoring/dashboard_api.py
- frontend/src/dashboard/types.ts
- frontend/src/dashboard/DemoSession.tsx
- frontend/src/dashboard/useDashboard.ts
- frontend/src/dashboard/MetricCard.tsx
- frontend/src/dashboard/HistoryChart.tsx
- frontend/src/dashboard/Dashboards.tsx
- frontend/src/dashboard/Dashboards.test.tsx
- tests/test_demo_dashboards.py
- docs/handovers/phase-02.md

Modified:
- backend/monitoring/__init__.py, api.py, responses.py
- frontend/src/App.tsx, api.ts, styles.css
- tests/test_foundation.py, test_service.py, test_documentation.py
- AGENTS.md, README.md
- docs/STATUS.md, ROADMAP.md, HANDOFF.md, ARCHITECTURE.md, API_CONTRACT.md,
  DECISIONS.md, PROJECT_CONTEXT.md, METRICS_CATALOG.md

Final fingerprint: 12 new files and 19 modified files, all monitoring-owned. Original Phase 0/1 completion
reports and dependency manifests/lockfiles remain unchanged. Ignored screenshots
are under var/phase-02; test state, session keys and DBs stay under monitoring-lab.

## API changes

Existing v1 envelope retained. Added demo-only GET /overview, /nodes, /nodes/<id>,
/metrics/latest, /metrics/history and GET /auth/session, POST /auth/login/logout.
Capabilities phase=2; demo authentication/dashboards/metrics/history flags true only
in demo. Collectors/live_sources/power_control always false. Detail is withheld for
students, job/event/count scope is enforced server-side, explicit demo-admin required.
Missing session 401, bad/duplicate query 400, CSRF 403, unknown worker 404, excessive
identity switches 429, live source requests 503. Keys/roles are never read from the
original app. The API contract documents full concrete shapes and parameters.

## Database changes

NONE to SQLite schema (still v1). Metrics/history are served by deterministic pure
functions, not stored. Existing mode/schema/path checks preserved. Authentication
uses signed mode-bound monitoring cookies and private 0600 per-DB key files beside
monitoring-owned SQLite; no accounts or original credential files are copied/read.

## Tested commands and outcomes

Run from monitoring-lab; this host uses bundled Node/pnpm via:

```bash
export PATH="/home/rana/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin:$PATH"
export PNPM_BIN=/home/rana/.cache/codex-runtimes/codex-primary-runtime/dependencies/bin/fallback/pnpm
"$PNPM_BIN" --dir frontend build
"$PNPM_BIN" --dir frontend test
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m unittest discover -s tests -v
./start_demo.sh --no-build
./stop_monitoring.sh
```

- Baseline before edits: 27 Python + 20 frontend tests PASS.
- Final Python: 49 tests PASS (22 demo API/auth/history, 20 foundation, 4 HTTP/
  lifecycle and 3 documentation). Includes cookie/rate-limit and real HTTP data checks.
- Final frontend: 35 tests PASS across two files; includes StrictMode abort coverage.
- Production TypeScript/Vite build PASS: 51 modules. No package installation needed.
- Final build/typecheck, documentation links/JSON/required handover fields and
  <=150-line HANDOFF: PASS. All 482 original source hashes and pre-existing Git
  status preserved; no added paths outside monitoring-lab. 84 total tests passed.
  No unresolved failing checks. No service remains running from this session.
- Browser desktop 1280x900: three worker cards/two history charts, no horizontal
  overflow, offline pi03 navigation, student process restriction, explicit demo-admin
  switch, processes, NFS mounted-versus-untested-I/O, missing/stale pi02 resources.
- Browser history/refresh: last-hour selection gave 121 samples; refresh succeeded;
  direct inspector reload retained range/tab/node. No hardware connections.
- Browser mobile 390x844: settled document no horizontal overflow, drawer/node
  navigation, worker selection/resources and missing thermal metric verified.
- Native captures: var/phase-02/cluster-mobile.png and node-mobile.png. Viewport reset,
  temporary tab closed, demo preview stopped. No service remains from browser QA.

Failures found/corrected:
- First history tests exposed Unix-grid end misalignment (60 instead of 61 samples
  for one query, and chart/card values differed). Sampling now anchors to requested
  end; determinism and chart/latest consistency tests passed afterward.
- One stale UI selector matched multiple valid cards; scoped to the CPU card.
- Unsupported testing-library exact options failed TypeScript; removed, build passed.
- Corrected an initial CSS heredoc append marker before building.
- StrictMode/bootstrap cleanup hardened against old aborted requests; per-read
  cookie refresh disabled to avoid stale in-flight session overwrite after switching.
- One batched mobile locator timed out during navigation; refreshed AX/native action
  established the intended node route and subsequent selection worked. Immediate
  post-resize overflow was transient; settled checks and captures had none.

Original test suites/hardware/Pi/NFS/MQTT/integration: NOT RUN and not contacted.

## Known issues

Demo identities are explicit passwordless allowlist choices, not production login.
Live accounts/role grants/trusted original-owner mapping and live adapters remain
unimplemented and gated. Replay outages are relative to requested history end;
no persistent incident/telemetry store. Cluster coverage intentionally 1/3 fresh.
Processes/mount/log records are demo-only fixtures, not existing live capabilities.
Linux /proc is still required by the unchanged process lifecycle helper.

## Unverified assumptions

Original installed endpoints/profile, Pi reachability, physical power, NFS I/O,
original database/WAL access, real telemetry availability and ESP32 remain unverified.
Synthetic Pi memory/disk/model details describe fixtures, not queried hardware.
No metric value, mounted row or simulated log is evidence about a real worker.

## Remaining tasks

None for Phase 2 acceptance. STOP; no Phase 3 work authorized.
Longer aggregated retention/export, real authentication, collectors and unrelated
feature pages remain future explicit assignments, not hidden phase acceptance tasks.

## Exact next step

After verified Phase 2 completion, wait for an explicit Phase 3 assignment. Recover
AGENTS/HANDOFF/STATUS/ROADMAP/contracts, inspect source/Git/tests before starting.
Do not automatically implement another feature or connect real hardware.

## Whether original project files changed

NONE. Final source/status audit passed against the fresh 525-file baseline
(482 original source files + 43 monitoring files). All retained changes are confined
to monitoring-lab. No original website/DB/service changes, deployment, destructive
commands, commit or push; no new dependency installation.

Suggested checkpoint: feat(monitoring): add deterministic demo cluster and node dashboards.

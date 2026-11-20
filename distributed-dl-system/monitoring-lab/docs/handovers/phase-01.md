# Phase 01 — Standalone foundation

Session date: 2026-11-18, Asia/Dhaka. Scope: explicitly assigned Phase 1 only.

## Phase objective

Build an independently runnable React/TypeScript/Vite + Flask/SQLite foundation
on localhost:8091, with branded responsive navigation, ten honest placeholder
routes, health/capabilities APIs, local lifecycle/configuration and behavior tests.
The user's explicit assignment expands the original scaffold-only Phase 1 plan
(ADR-017); functional metrics/feature pages and collectors remain later work.

## Completion status

COMPLETE_VERIFIED: application/build/browser/documentation acceptance and the
original-source audit passed. Completed phases: 0 and 1. Phases 2–10 NOT_STARTED.
STOPPED before Phase 2.

## Features implemented

- Independent factory/configuration and Waitress entrypoint; default demo,
  127.0.0.1, port 8091; configurable loopback binding/port with input validation.
- React + TypeScript + Vite build with BrowserRouter. Styles follow the inspected
  original palette (#17614c green, #f4f6f3 background, white rounded cards) without
  importing/modifying original assets or serving from the original website.
- Responsive sidebar/header, desktop collapse, mobile menu/close behavior, skip
  link, mode fetched from capabilities, loading/error/retry/timeout components.
- Ten browser routes: /, /nodes, /jobs, /scheduler, /checkpoints, /recovery, /cache,
  /nfs, /power, /settings. Each explicitly says Not implemented yet. Unknown page
  renders a not-found view; deep-link refresh works through the Flask SPA fallback.
- Public namespaced health/capabilities APIs, v1 response/error envelopes, generated
  request IDs, no-store/nosniff/CSP, method/unknown API handling and no session cookie.
- Transactional monitoring SQLite initialization with schema/checksum validation,
  project-contained paths, mode isolation and no unknown-schema repair.
- Demo launcher builds/starts/waits for readiness, records exact PID identity;
  stop sends SIGTERM only to its recorded monitoring process. Duplicate launch,
  immediate restart and occupied/unrelated process safety are tested.
- Independent requirements/lockfiles, .env.example, local .gitignore, README and tests.
- Demo/live config exists; both explicitly disable collectors/live sources/auth/
  metrics/history/power control. No synthetic measurements or original private data.

## Files created/modified

All paths relative to monitoring-lab. Created 33 source/documentation files:

```text
.env.example
.gitignore
README.md
requirements.txt
requirements.lock.txt
start_demo.sh
stop_monitoring.sh
backend/monitoring/__init__.py
backend/monitoring/__main__.py
backend/monitoring/api.py
backend/monitoring/config.py
backend/monitoring/database.py
backend/monitoring/responses.py
scripts/service.py
frontend/index.html
frontend/package.json
frontend/pnpm-lock.yaml
frontend/pnpm-workspace.yaml
frontend/tsconfig.json
frontend/vite.config.ts
frontend/src/main.tsx
frontend/src/App.tsx
frontend/src/api.ts
frontend/src/routes.ts
frontend/src/styles.css
frontend/src/test-setup.ts
frontend/src/App.test.tsx
frontend/src/components/Feedback.tsx
frontend/src/components/PlaceholderPage.tsx
tests/test_foundation.py
tests/test_service.py
tests/test_documentation.py
docs/handovers/phase-01.md
```

Modified 8 existing documents: AGENTS.md, docs/STATUS.md, docs/ROADMAP.md,
docs/HANDOFF.md, docs/DECISIONS.md, docs/API_CONTRACT.md, docs/ARCHITECTURE.md,
docs/PROJECT_CONTEXT.md. METRICS_CATALOG and permanent Phase 0 report unchanged.
No obsolete .npmrc remains; pnpm 11 local configuration is in pnpm-workspace.yaml.
Ignored generated files: .venv, .cache, frontend/node_modules, frontend/dist, var
(databases, lifecycle/log files, disposable tests, mobile screenshot). No secrets added.

## API changes

Implemented only GET /api/monitoring/v1/health and /capabilities, concretizing the
existing v1 proposal. Health is liveness, not cluster/database readiness.
Capabilities returns phase=1 and true health/capabilities/page_shell flags; false
for authentication/metrics/history/collectors/live_sources/power_control.
Error mapping and request IDs are documented in API_CONTRACT. All other proposed
APIs remain unimplemented JSON 404; API/asset misses never receive SPA HTML.
No original API changed. No authentication/owner-scope implementation is claimed.

## Database changes

New monitoring-only local SQLite schema v1:
- schema_migrations: version, checksum, applied_at.
- app_metadata: key/value, currently only mode.
Default files: var/demo/monitoring.sqlite3 and var/live/monitoring.sqlite3.
MONITORING_DATABASE can override only to a resolved project-contained .db/.sqlite3;
symlink escapes and original-project paths are rejected before connection.
Initialization is idempotent and transactional. Mode/schema/checksum mismatch
rejects reuse; existing original DBs were never opened or modified.
No telemetry, user accounts, source registry or job table is implemented yet.

## Tested commands and outcomes

Run from monitoring-lab, after setup; normal Node/pnpm installations can use pnpm.
On this host the following overrides select bundled executables without copying
packages from the original project:

```bash
export PATH="/home/rana/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin:$PATH"
export PNPM_BIN=/home/rana/.cache/codex-runtimes/codex-primary-runtime/dependencies/bin/fallback/pnpm
```

Actual completed commands/checks:

| Command/check | Outcome |
|---|---|
| `python3 -m venv .venv` | PASS; independent environment |
| `PIP_CACHE_DIR="$PWD/.cache/pip" TMPDIR="$PWD/.cache/tmp" .venv/bin/python -m pip install --retries 0 --timeout 20 -r requirements.txt` | PASS with authorized registry access after restricted DNS failure |
| `.venv/bin/python -m pip freeze > requirements.lock.txt` | PASS; 9 resolved packages locked; initial cache-disabled warning did not affect freeze |
| From frontend: `"$PNPM_BIN" install --ignore-scripts --frozen-lockfile --config.stateDir="$PWD/../.cache/pnpm/state"` | PASS; local store confirmed, 153 installed packages, 204 lock entries checked |
| From frontend: `"$PNPM_BIN" build` | PASS; TypeScript + Vite production build, 45 modules |
| From frontend: `"$PNPM_BIN" test` | PASS; 20 tests, one file |
| `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m unittest discover -s tests -v` | PASS; final full run: 27 tests (24 API/DB/routing/lifecycle + 3 memory checks) |
| `bash -n start_demo.sh stop_monitoring.sh` | PASS |
| `./start_demo.sh --no-build`, then `./stop_monitoring.sh` | PASS; actual browser preview at default 8091, now stopped |
| Startup suite's normal `./start_demo.sh` | PASS; builds/starts without original app/Pis, forced demo, HTTP health/capabilities and all ten deep links |
| Default/alternate port, duplicate start, immediate restart, unrelated/occupied process tests | PASS; no unrelated signal or forced kill |
| Demo app creation/API reads with socket.connect blocked, original module import check | PASS; no external sources/original imports |
| Browser: desktop 1280x900 | PASS DOM/control checks: mode, collapse/expand, navigation, refreshed /nodes; no horizontal overflow |
| Browser: mobile 390x844 | PASS: hidden closed nav, menu opens, link closes menu, heading/placeholder and settled no-overflow check |

Browser viewport override was reset and temporary tab closed. Mobile screenshot:
var/phase-01/mobile.png (ignored local evidence). IAB full-page screenshot method
was unavailable; native screenshot fallback was used, so no full-page desktop
screenshot is claimed. All browser control used the CUA API.

Final documentation checks: PASS. Final full Python suite: 27 passed; frontend:
20 passed. Build/typecheck and shell syntax: PASS. Source audit: all 482 original
baseline files unchanged, no new source paths outside monitoring-lab, and initial
Git status preserved. Retained changes: 33 new files and eight modified documents.
The current tests/test_documentation.py replaces historical Phase 0 assertions
about exact ten-file Markdown-only trees; those original report scripts remain
unchanged historical evidence rather than current regression tests.

Encountered failures/corrections:
- Restricted DNS prevented the first pip download; registry access succeeded after
  native tool authorization. No installed original environment was reused.
- pnpm 11 ignored legacy non-registry .npmrc settings, temporarily creating store,
  metadata and state outside the project at 22:46. Birth times confirmed they were
  task-created. They were moved intact into .cache/pnpm (including initial-global-
  cache/state directories), leaving no task-created pnpm directories at those
  original global paths. Supported workspace config/explicit stateDir now applies.
- A --state-dir option was unsupported; corrected to --config.stateDir. Forced
  offline reinstall lacked registry metadata; online locked reinstall passed.
- First build failed on an unsupported testing-library exact option; corrected.
- A build command from project root failed due to missing package.json; corrected cwd.
- Browser preview startup found TIME_WAIT collision in the pre-bind check; corrected
  SO_REUSEADDR and verified immediate restart in the lifecycle test.
- Browser review found offscreen mobile links remained accessible; visibility now
  hides closed navigation, and browser recheck passed. An immediate resize sample
  transiently reported overflow; after settled layout the viewport had no overflow.
- First Python test run warned of unclosed send-file responses; tests now close them.
All completed final application/build checks pass; no unresolved application test failure.
Original regression, live cluster, hardware/MQTT/NFS or integration tests: NOT RUN.

## Known issues

All feature pages are intentional placeholders. Authentication, trusted owner/role
mapping, actual/simulated telemetry and live adapters remain later phases. Public
shell/health/capabilities expose no private original data. Background helper is
Linux-specific (/proc). Node/pnpm require the documented PATH on this machine.
Default port cannot be used while another service owns it; launcher fails safely.
Initial package installation requires internet; running the built demo does not.

## Unverified assumptions

The original deployment profile/endpoints, Pi/NFS/ESP32 status, original DB/WAL
permissions, clock sync and future authenticated source access remain unverified.
Cross-platform process lifecycle is unsupported; it was tested only on this Linux host.
No claim is made about real metric availability or student/admin authorization yet.

## Remaining tasks

None for Phase 1 acceptance. Phases 2–10 remain NOT_STARTED. Do not implement
auth/demo data/collectors/features now. Current preview process is stopped.

## Exact next step

Wait for explicit Phase 2 — Contracts, auth and deterministic demo data assignment. Begin by recovering persistent context and
inspecting actual source/Git/tests; do not reuse original credentials or databases.

## Whether original project files changed

NONE. Final hashes/status verified all 482 original baseline source files unchanged.
All 33 newly retained files and eight modified source documents are in monitoring-lab.
Original dirty changes were preserved; no service/DB/website/Pi modification,
deployment, destructive command, commit or push. Task-created package-cache paths
were relocated rather than deleted. Ignored original runtime files are not part
of the source fingerprint, and no original runtime reader/initializer was invoked.

Suggested checkpoint message: feat(monitoring): add standalone Phase 1 foundation.

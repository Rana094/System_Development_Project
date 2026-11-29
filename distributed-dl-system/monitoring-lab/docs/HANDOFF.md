# Monitoring Lab handoff

Updated2026-11-29, Asia/Dhaka. Read ../AGENTS.md first.

## Current phase

Phase6 resumed completion COMPLETE_VERIFIED, explicitly reassigned after Phase10. STOP.
Phases0–10 complete for their scoped acceptance; no full-hardware/integration readiness claim.
Only /checkpoints,/settings remain unrelated placeholders. Live/private verification pending.
Current phase report:docs/handovers/phase-06.md. Earlier Phase10 gap statements historical.

## Current architecture / important files

Independent React/TS/Vite + Flask/Waitress + own mode-bound SQLitev3, localhost8091 default.
14top-level routes including new /alerts. No original website or service integration.

- frontend/src/operations/RecoveryPage.tsx:shared /recovery,/power workspace. Separate
  node/agent/demo ESP32/simulated power/electrical unknown,local action retry,worker filter,
  failure/checkpoint/restore/attempt/migration timelines. Actual ESP32 NOT_INSTRUMENTED.
- operations/AlertsPage.tsx and RuleEditor.tsx:8rules/scenario evaluator,explicit clock,
  active/resolved/unacknowledged/filter/pending/ack/history/local notification UI.
- operations/shared.tsx,types.ts,operations.css:typed simulated data guards,abortable reads/
  mutations,mode/role safety,feedback/responsive style. Tests and backend-derived fixtures
  in Operations.test.tsx/test-fixtures.json. No frontend generated metrics/randomness;
  crypto UUID only request identity for idempotent simulated action retry.
- backend/monitoring/operations_api.py,recovery_demo.py:additive server catalogs,limits/
  counts/clock; existing admin/CSRF/demo-only writes and SQLitev3 persistence reused.
- tests/test_operations.py:14new API/persistence/safety/catalog tests. Existing
  test_hardening.py25engine/security cases retained. test_service verifies HTTP eval/ack/
  restart; test_documentation checks resumed Phase6 completion and memory.
- Capability phase remains10 (highest contract); recovery_ui/alert_ui=true. Actual power
  and integration flags false. No new endpoint/schema/migration/dependency/collector.

## Safety and semantics

Demo-admin only for global operations, CSRF writes. Student sees permission view, no data
calls; role changes clear/abort. Live/hybrid /recovery,/power,/alerts show disabled controls
without simulated reads; API read/alert mutations503, recovery action403 before auth/DB.
No SSH/MQTT/reboot/relay/ESP32/real recovery transport. Simulated power never changes
heartbeat/connectivity; all electrical state unknown. Simulation can change demo node
connectivity/recovery evidence only. Fake local job independent of jobs/scheduler replay.

Default3evaluation steps advances30simulated seconds, not wall time. Duration/hysteresis/
dedup valid-sample/epoch/gap rules persist. Missing/stale never resolves active alerts.
Rule revision409 requires refresh/current revision; config change not health recovery.
Ack idempotent, not resolve; critical resets ack. Local inbox/history only, no external
message or browser notification permission. Retry same recovery request ID is safe; an
uncertain scenario evaluation may already advance clock, so refresh before reevaluating.

## Earlier features retained

Demo cluster/node/NFS/cache/jobs/scheduler/experiments/reports work independently/offline.
Phase8 explicit node/NFS polling cached with120point volatile history,source backoff and
no actual-to-demo fallback. Sidecar optional/not installed on Pis. NFS per-mount payload/
RPC deltas, NIC !=NFS, mount metadata !=I/O health, no server Pi assumed.
Phase9 owner-only local sealed snapshot API default closed; no real grants provided.
No direct original SQLite/legacy import/pickle. Separate infrastructure tokens cannot
read private application snapshots. Phase10 Host/CSRF/token/read-lock/due-thread/gzip/
lazy chart-table/backup hardening retained; no integration,frame/SSO/proxy/prefix installed.
Read INTEGRATION_GUIDE,DEPLOYMENT,TEST_RESULTS,LIMITATIONS for actual readiness/rollback.

## Verified commands (from monitoring-lab)

```bash
export PATH="/home/rana/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin:$PATH"
export PNPM_BIN=/home/rana/.cache/codex-runtimes/codex-primary-runtime/dependencies/bin/fallback/pnpm
"$PNPM_BIN" --dir frontend build
"$PNPM_BIN" --dir frontend test
"$PNPM_BIN" --dir frontend exec vitest run src/operations/Operations.test.tsx
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m unittest discover -s tests -v
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m unittest discover -s tests -p test_operations.py -v
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m unittest discover -s tests -p test_documentation.py -v
```

Build first; lifecycle tests need loopback permission and no preexisting instance. Tests
use var/tests only. Default start_demo.sh/stop_monitoring.sh and foreground modes tested.
For demonstration:start_demo,choose Demo administrator,open /recovery or /power and /alerts.
Do not stop another user's monitor. No owned server/tab left after verification.

## Latest tests / evidence / failures

Baseline236Python+115frontend PASS. Final250Python+140frontend=390PASS, no skips/failures;
83module build/typecheck PASS.14new Python,24new UI+1route. HTTP eval/ack/restart persistence
and desktop/mobile/all6live/hybrid disabled routes PASS. Mode switch reboots student and
withholds data. Desktop1265<=1265/mobile375<=375; final demo console clean.
Fixture power didn't change connectivity/electrical state; recovery records distinct;
15warning alerts/ack;CPU82revision2persisted across reload;offline detection timeline PASS.

Initial nullable-capability build and test-only role option corrected; first UI run4wrong
assertions fixed (duplicate text/filtered ID),actual rule conflict+reload verified. Final
suites PASS. Exact commands/failures in phase06report/TEST_RESULTS. Evidence ignored under
var/phase-06-completion/:baseline logs,python.log,frontend.log,build.log,operations logs,
browser-results.json,recovery-desktop.png,alerts-desktop.png,alerts-mobile.png,
hybrid-disabled.png,isolation-audit.json,changed-files.txt. Temp tabclosed/viewport reset;
3own previews stopped. No actual hardware call or external notification.

## Constraints / known problems / exact next action

Actual Pi sidecar/NFS/collector overhead and private source/auth/coherent capture remain
pending. Historical pi01 verification is not current health. No live alert evaluator,
real ESP32/electrical/power controls or external notifications. Own persistent records/
logs unpruned; live histories volatile, backups exclude them. Two unrelated placeholders.

Original482hashes unchanged;9new+26modified monitor files vs session baseline, no removals.
Preexisting Phase9/10 dirty work preserved. No original file/service/DB/auth/schema/website
change,Pi install/SSH/restart,NFS config/probe,job/cache/scheduler action or integration.
Implementation stopped after completed Phase6. User subsequently authorized a GitHub
checkpoint on2026-11-29: commit the accumulated monitoring-only Phase9/10/6 work and push
main to Rana094/System_Development_Project. No new implementation or integration assigned.
Checkpoint title:feat(monitoring): complete standalone monitoring workflows.
Git-only session:documentation tests3PASS; staged whitespace/isolation checks required
before commit. Previous390tests/build results above retained; suites not repeated here.

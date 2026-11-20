# Phase 08 — Live Node and NFS Monitoring

Session2026-11-21, Asia/Dhaka. Explicit Phase8 assignment; STOP after8.

## Phase objective

Read-only live adapters for pi01/pi02/pi03, optional independent Linux sidecar for
missing metrics, configurable endpoints/server labels, source health and demo/live/
hybrid behavior. Finish using fixtures where hardware inaccessible, marking real
verification PENDING without claiming successful deployment/testing.

## Completion status

COMPLETE_VERIFIED for implementation and tested acceptance.170Python+113frontend
tests PASS(283total), build/typecheck, real HTTP loopback startup, actual pi01 adapter/
browser and docs/source-isolation acceptance PASS. Hardware verification separately
PENDING as explicitly allowed by the user:pi02/pi03 unreachable at inspected addresses,
all Pi sidecars deliberately uninstalled, real Pi NFS counters unverified.
Phases0–5/7 COMPLETE_VERIFIED; Phase6 IN_PROGRESS; Phases9–10 NOT_STARTED.

## Features implemented

- Source-inspected existing GET /health and /resources adapters with identity/finite
  schema validation, bounded response projection and source timestamps. No original
  imports or current_job/allocation/lease/IP passthrough.
- Legacy RAM/disk GiB conversion labeled approximate; resources opt-in because it
  blocks CPU0.2s and updates shared network sampler. Ambiguous legacy network rates null.
- Optional standalone Python stdlib sidecar:aggregate/per-core CPU, RAM/swap, CPU thermal,
  uptime, confirmed local-root disk, per-NIC RX/TX, mount catalog/per-mount NFS payload/
  completed RPC statistics and sampled heartbeat. No NFS payload or commands.
- mountstats1.0/1.1, RPC8/9columns, exact unsigned64 string counters, server READ/WRITE
  payload fields, RTTms normalized, retransmission cohort semantics. Epoch/reset/missing/
  first/gap protection; elapsed uses remote monotonic, never request or wall-clock delta.
- Explicit source polling with max3node tasks, fixed GET paths, proxies/redirects off,
  body/time limits, independent health/resource/sidecar backoff/freshness and bounded
 120point/key memory history. No SQLite migration. No silent source/demo fallback.
- Independent live bearer roles; student aggregate capacity only, admin detailed node/
  core/NIC/NFS/collector/history. Demo cookie never grants actual access. Token UI memory
  only, clear/reload removes it. All live/hybrid power controls disabled.
- Separate actual workspace and charts; demo offline unchanged, hybrid separates
  synthetic routes and /live actual surface. Missing data never becomes frontend random data.
- Source configuration examples, private non-overwriting local token helper,
  foreground start, local sidecar packaging/launcher/service template and manual
  per-Pi instructions. No automatic transfer/install or existing service interaction.

Verified inspected findings:

- agent/agent.py health at line337/resources352 return the documented fields. No
  existing per-core/swap/uptime/NFS endpoint. Jobs/download/control paths not invoked.
- node identity is DL_NODE_ID or hostname; exact piXX match required.
- config/nodes.json contains three Tailscale agent addresses. NFS client configuration
  contains alternate LAN addresses for pi02/pi03 and a separate server address; this
  does not establish which machine hosts NFS. No role/address inferred or rewritten.
- pi01 health/resources matched identity; normalized actual adapter and live UI/history
  worked. Pi02/Pi03 failed on both inspected address profiles. No physical power conclusion.

## Files created/modified

All relative to monitoring-lab.23 created,24 modified,0 removed.

Created:

- backend/monitoring/live_adapters.py
- backend/monitoring/live_api.py
- backend/monitoring/live_config.py
- backend/monitoring/live_runtime.py
- backend/monitoring/live_transport.py
- config/live-agents.inspected-example.json
- config/live-nodes.example.json
- docs/LIVE_MONITORING.md
- docs/handovers/phase-08.md
- frontend/src/live/LiveChart.tsx
- frontend/src/live/LiveWorkspace.test.tsx
- frontend/src/live/LiveWorkspace.tsx
- frontend/src/live/live-test-fixtures.json
- frontend/src/live/live.css
- frontend/src/live/types.ts
- scripts/create_live_token.py
- scripts/package_sidecar.sh
- sidecar/linux_metrics.py
- sidecar/monitoring-sidecar.service.example
- sidecar/run_sidecar.sh
- sidecar/serve.py
- start_monitoring.sh
- tests/test_live_monitoring.py

Modified:

- .env.example
- AGENTS.md
- README.md
- backend/monitoring/__init__.py
- backend/monitoring/__main__.py
- backend/monitoring/api.py
- backend/monitoring/config.py
- backend/monitoring/demo_auth.py
- backend/monitoring/experiments.py
- backend/monitoring/nfs_schema.py
- backend/monitoring/operations_api.py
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
- frontend/src/routes.ts
- tests/test_documentation.py
- tests/test_foundation.py

Ignored artifacts only under var/:private preview token, monitoring DB, test logs/
fixtures, sidecar-bundle and phase-08 evidence. No original tracked/untracked work reset.

## API changes

New GET-only /api/monitoring/v1/live/session,overview,nodes,nodes/{id},nfs,
collectors,history. Independent bearer auth, no demo authorization or URL/config
mutation endpoint. Student aggregate only; detail403; missing auth401; demo/unconfigured
live503; unknown/repeated query400; bad node404; writes405.
capabilities.phase8; mode demo/live/hybrid. live_monitoring UI available; collectors/
live_sources true only for configured non-demo sources, not proof of reachability.
Existing demo contracts unchanged except explicitly additive hybrid mode support.
Full wire/schema/units/bounds/freshness/authorization in API_CONTRACT and LIVE_MONITORING.

## Database changes

None. SQLitev3/checksums retained; hybrid uses its own mode-bound store/session.
Actual telemetry/history in bounded process memory,120points/key, no backfill after restart.
Hybrid experiment seeding remains synthetic; recovery/alerts simulator intentionally
demo-only and incomplete. No original database opened or modified by the implementation.

## Tested commands and outcomes

From monitoring-lab:

```bash
export PATH="/home/rana/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin:$PATH"
export PNPM_BIN=/home/rana/.cache/codex-runtimes/codex-primary-runtime/dependencies/bin/fallback/pnpm
"$PNPM_BIN" --dir frontend build
"$PNPM_BIN" --dir frontend test
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m unittest discover -s tests -v
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m unittest discover -s tests -p test_live_monitoring.py -q
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m unittest discover -s tests -p test_documentation.py -q
./scripts/package_sidecar.sh
PYTHONDONTWRITEBYTECODE=1 python3 var/sidecar-bundle/serve.py --help
PYTHONDONTWRITEBYTECODE=1 python3 sidecar/serve.py --node-id local-validation-host --once
```

- Baseline141Python+98frontendPASS. Final170Python/113frontendPASS, no skips/failures.
  TypeScript/Vite production build77modulesPASS.283automated tests total.
- New29backend tests:kernel CPU guest/iowait/reset, memory/swap, network elapsed/reset,
  NFS byte/RPC scope/units/version/missing/malformed/overflow, local-root NFS skip,
  missing kernel components, boot/remount/namespace epochs; private legacy projection,
  identity/finite guards, LiveNfsCollector protocol/capture, monotonic deltas, inert
  runtime/history baseline/gap/staleness/backoff/no fallback/mount unknown/removal/
  restart/source isolation; config/demo ignore/auth/roles/hybrid/query/DB/network
  boundaries; actual loopback HTTP proxy/redirect/body/JSON/GET enforcement and sidecar
  cached/auth/405; foreground live+hybrid startup; token0600/no-overwrite/path safety.
- New14frontend tests plus1route case:live authorization/no demo identity/token header/
  cookies/storage, aggregate student scope, actual source labels, hybrid, node selection,
  NFS metadata, gaps/time axis, loading/error/retry/logout/deep links. Earlier98retained.
- Existing default8091/start/stop/configured-port/occupied/unrelated-PID tests retained.
  New foreground subprocess test serves built SPA/live API in live and hybrid against
  loopback agent fixture, explicitly NOT hardware evidence.
- Actual pi01 GET health/resources and normalized AgentAdapter PASS. No private
  resource payload fields saved. Source configuration/read requests only, no commands.
- Actual local Linux sampler PASS:16cores,RAM/uptime/NIC/local root observed, thermal
  unavailable, no NFS mounts. Source local-validation-host, not a Pi.
- Local sidecar bundle preparation and packaged CLI help PASS, no copy/install on Pis.
- Real foreground browser preview:MONITORING_MODE=live,MONITORING_SOURCES=
  config/live-agents.inspected-example.json, private token environment and own
  var/phase-08/preview.sqlite3 via ./start_monitoring.sh on127.0.0.1:8091.
  Ctrl+C stopped only that owned foreground process; no original service changed.
- Browser1280x900/390x844PASS:real pi01 values/history,1of3coverage, honest unavailable
  pi02/pi03/NFS, actual source labels, mobile menu and token clearing. Width1265<=1280/
 375<=390, no horizontal page overflow. Application console warnings/errors empty.
  Token cleared, viewport reset, own temporary tab closed, preview stopped.
- Direct browser storage inventory is unavailable in read-only DOM tooling; unit tests
  cover empty local/sessionStorage. AX/DOM verified cleared password field/data view.
  This was a verification-tool limitation, not an application error.
- Docs PASS:required files/links/JSON/statuses/headings and105line HANDOFF.
  Final isolation PASS:482original source hashes and existing Git status unchanged;
 23new+24modified monitoring files, no removals. Evidence isolation-audit.json.

Earlier failures resolved:initial TypeScript nullable capabilities check fixed before
buildPASS. First new backend25PASS/1FAIL matched the word allocation in explanatory
note, not a leaked field; corrected to test the JSON key, all subsequent suites PASS.
A final regression also verifies failed NFS catalog marks retained mount state unknown,
rather than claiming currently mounted; successful disappearance is not_observed.
No unresolved implementation test failure.

## Known issues

| Hardware verification | Result / evidence |
|---|---|
| pi01 existing agent health/resources/normalized actual pipeline | PASS; hardware-check.json,actual-agent-pi01.json,browser images/history |
| pi02 original Tailscale and inspected NFS-client LAN address | PENDING; connection failures/timeouts |
| pi03 same two inspected profiles | PENDING; connection failures/timeouts |
| Sidecar deployment/kernel metric acceptance on ALL Pis | PENDING; deliberately not installed |
| Real Pi per-core/swap/uptime/independent NIC/NFS counters | PENDING; fixture/local-host evidence only |
| Actual NFS server identity/responsiveness/per-mount throughput/RPC | PENDING; no role assumed, payload probe or server connection |

Phase6 recovery/alerts UI/full acceptance remains incomplete; no live jobs/cache/recovery/
original account mapping introduced. No telemetry persistence/pruning. Histories reset
after restart. Supported parser/layout/namespace must be verified on each actual Pi.
IPv4 loopback tested; other transport/deployed variants require operator verification.
Source reachability never proves electrical power; mounted metadata never proves I/O health.

Evidence under ignored var/phase-08/:hardware-check.json,actual-agent-pi01.json,
local-kernel-snapshot.json,live-desktop.png,live-workers-desktop.png,
nfs-unavailable-desktop.png,live-mobile.png,isolation-audit.json.
Logs:var/phase8-python.log,var/phase8-frontend.log,baseline logs.

## Unverified assumptions

Checked-in addresses/config do not prove installed topology. Pi02/Pi03 could need updated
routing/address configuration; failed GET does not prove power off. Sidecar host/mount/
network namespaces must match worker context. Kernel/sensor access/version support on
each Pi unverified. Fixture-origin fields describe wire contracts, not actual experiments.
No Pi hosts the NFS server by assumption; only observed source metadata/config labels.

## Remaining tasks

None for assigned Phase8 implementation under user's fixture-completion exception.
Hardware verification remains PENDING as above; requires operator manual installation/
configuration/access, not automatic deployment. Phase6 unfinished and future9–10 outside scope.

## Exact next step

STOP after Phase8. Operator may follow LIVE_MONITORING manual per-Pi instructions,
configure matching distinct source tokens/addresses and record each PENDING acceptance
result before claiming full hardware coverage. Do not start Phase9 or silently finish6.
Suggested commit message:feat(monitoring): add read-only live node and NFS collectors.
User may review/checkpoint these47files; no automatic commit/push.

## Whether original project files changed

None. All482original source hashes match baseline, original dirty/untracked Git state
unchanged, no original additions/removals. Only monitoring-lab files changed.
No original website/database/service configuration edits, Pi installation/SSH, existing
agent restart, NFS change/payload read, ML job/cache/scheduler action, power/MQTT/relay
command, deployment, commit or push. Legacy GET/resources' in-memory sampler effect is
explicitly documented; no durable source state or running job was changed.

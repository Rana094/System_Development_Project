# Monitoring Lab handoff

Updated2026-11-21, Asia/Dhaka. Read ../AGENTS.md first.

## Current phase

Phase8 implementation COMPLETE_VERIFIED — Live Node and NFS Monitoring. STOP after8.
Actual hardware checks separately PENDING under user's explicit fixture-completion allowance.
Phases0–5/7 COMPLETE_VERIFIED; Phase6 IN_PROGRESS; Phases9–10 NOT_STARTED.
Phase6 backend retained; recovery/alerts UI/full engine acceptance still incomplete.

## Implemented architecture and files

Read backend/monitoring/live_config.py,live_transport.py,live_adapters.py,live_runtime.py,
live_api.py; sidecar/linux_metrics.py,serve.py; frontend/src/live/; tests/test_live_monitoring.py.
Flask/Waitress + React/TS/Vite, localhost8091 default. SQLitev3 unchanged, modes separated.
Factory inert; __main__/start_monitoring.sh explicitly start/close live polling thread.
GET APIs read cache only. Max3node tasks, fixed GET origins/paths, timeout/body/backoff bounds.
Histories120points/source/entity/metric in process memory, no restart backfill/DB migration.

- config/live-nodes.example.json:documentation IP placeholders, no automatic activation.
- config/live-agents.inspected-example.json:checkout node addresses, not deployment proof.
- scripts/create_live_token.py:new0600token under var only, refuses overwrite/escape.
- scripts/package_sidecar.sh:local bundle only, never SSH/copy/install on Pis.
- sidecar/run_sidecar.sh and monitoring-sidecar.service.example:manual operator artifacts.
- docs/LIVE_MONITORING.md:full per-Pi installation/config/modes/semantics/verification.
- docs/API_CONTRACT.md Phase8 section authoritative; handovers/phase-08.md full manifest.

## Modes, auth and semantics

Demo default ignores live config/secrets and makes no connections. Old simulated surfaces
still work offline. Live actual workspace /,/nodes(/:id),/nfs,/live; demo data APIs503.
Hybrid separates simulation routes and /live actual surface. No live failure ->demo fallback.
Independent configured admin/student bearer grants; demo identity/cookies/original sessions
never authorize actual API. Student fresh aggregate capacity only; details admin. UI token
in memory, no URL/cookie/local/sessionStorage persistence, clear/reload drops it.
Actual APIs /api/monitoring/v1/live/session,overview,nodes,nodes/<id>,nfs,collectors,history.
Legacy job/cache/report/recovery adapters stay synthetic/disabled live; all power controls
hard-disabled live/hybrid. Phase6 simulator intentionally demo-only, not completed here.

Legacy /resources reads CPU0.2s and changes shared in-memory network baseline; opt-in
read_resources. Drop current_job/allocation/lease/IP and omit ambiguous network rates.
Rounded GiB resource bytes marked approximate. Sidecar adds per-core/swap/uptime/NIC/NFS.
Sidecar reads bounded proc/sysfs and confirmed local root statvfs, never NFS payload paths.
CPU guest excluded, idle+iowait idle; counter regressions/gaps/baseline missing null.
Per-NIC separate, selected interface only for node rates, no aggregate across interfaces.
NFS bytes4/5 server payload, completed RPC operations/transmissions/RTTms normalized,
monotonic elapsed protected by boot/process/mount/namespace/root/device/age/RPC epoch.
First/reset/missing/gap null, no NFS server host inferred, no NIC-as-NFS or bind alias sums.
Mount presence metadata, io_health not_probed; removed not_observed, catalog unavailable
!=empty. Configured sidecar primary even on failure; stale retained values explicitly labeled.

## Verified commands (from monitoring-lab)

```bash
export PATH="/home/rana/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin:$PATH"
export PNPM_BIN=/home/rana/.cache/codex-runtimes/codex-primary-runtime/dependencies/bin/fallback/pnpm
"$PNPM_BIN" --dir frontend build
"$PNPM_BIN" --dir frontend test
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m unittest discover -s tests -v
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m unittest discover -s tests -p test_live_monitoring.py -q
./scripts/package_sidecar.sh
PYTHONDONTWRITEBYTECODE=1 python3 var/sidecar-bundle/serve.py --help
PYTHONDONTWRITEBYTECODE=1 python3 sidecar/serve.py --node-id local-validation-host --once
```

Actual foreground preview verified using MONITORING_MODE=live,MONITORING_SOURCES=
config/live-agents.inspected-example.json, private monitoring token env and an own
var/phase-08/preview.sqlite3 with ./start_monitoring.sh. Stop this foreground with Ctrl+C;
stop_monitoring.sh only owns its background launcher record. Preview stopped/tabclosed.
Default ./start_demo.sh /stop_monitoring.sh regression retained. Never stop user's old server.

## Latest checks and actual hardware limits

Final170Python+113frontend PASS(283total), no skips/failures. Build/typecheck77modules PASS.
New29backend/14frontend tests plus1route cover parser/transport/deltas/source failure/
privacy/bounds/auth/modes/history/sidecar HTTP/token helper and real live+hybrid loopback startup.
Browser desktop1280x900/mobile390x844 PASS with REAL pi01 resources,1of3 coverage,
missing workers/NFS truthful, no overflow, no app console warnings/errors, menu/token clear.
Viewport reset, own temporary tab closed, token cleared, owned foreground server stopped.
Local bundle/packaged help PASS, no Pi transfer. Earlier failures recorded in STATUS.
Docs/links/JSON/handoff audit PASS;482original hashes/status preserved,23new+24modified
monitoring files, none removed. No commits/pushes.

Actual evidence in ignored var/phase-08/:
- hardware-check.json:pi01 health/resources identity PASS; pi02/pi03 Tailscale+LAN failed.
- actual-agent-pi01.json:normalized actual metrics, no private jobs/leases/IP fields.
- local-kernel-snapshot.json:local-validation-host16cores/RAM/uptime/NIC/root;
  thermal missing/no NFS mounts. This is NOT Pi evidence.
- live-desktop.png,live-workers-desktop.png,nfs-unavailable-desktop.png,live-mobile.png.
- isolation-audit.json. Logs var/phase8-python.log,var/phase8-frontend.log.

Pi02/Pi03 actual agent verification PENDING. ALL Pi sidecar/per-core/swap/uptime/NIC/
NFS deployment+metric acceptance PENDING:sidecars deliberately not installed. Real NFS
server identity/I/O health not verified. Fixture success never proves hardware success.

## Integration constraints and exact next action

Only monitoring-lab writable; original482 source files/dirty Git state preserved.
No original imports/DB migrations/website/session/service changes, Pi deployment/SSH,
agent restart/NFS config/payload probe, job/cache/scheduler operation, power/MQTT command.
STOP after8. Operator may manually install optional sidecar in new locations and verify
PENDING checks using LIVE_MONITORING instructions; no automatic deployment authorized.
Phase9 NOT_STARTED; Phase6 remains incomplete. Suggested checkpoint:
feat(monitoring): add read-only live node and NFS collectors.

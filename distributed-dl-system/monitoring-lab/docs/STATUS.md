# Current status

Updated2026-11-21, Asia/Dhaka.
**Phase8 implementation — COMPLETE_VERIFIED:Live Node and NFS Monitoring.**
Hardware verification is separately PENDING where inaccessible/uninstalled, per the
user's explicit fixture-completion exception. Phases0–5/7 COMPLETE_VERIFIED;
Phase6 IN_PROGRESS; Phases9–10 NOT_STARTED. STOP after Phase8.

## Implemented and working

- Read-only existing agent /health,/resources adapters; exact piXX identity checks,
  safe projections, rounded GiB labels and deliberately unavailable ambiguous network rates.
- Optional standalone dependency-free Linux sidecar:aggregate/per-core CPU, RAM/swap,
  recognized CPU thermal, uptime, confirmed local-root disk, per-NIC RX/TX, kernel mount
  catalog/per-mount NFS payload/RPC counters and sampled collector heartbeat.
- Supported mountstats1.0/1.1 and RPC8/9column layouts, exact unsigned64 decimal counters,
  epoch/reset/missing gaps, remote monotonic elapsed, completed RPC RTT/retransmissions.
  No NIC-wide traffic called NFS throughput, server role guessed or NFS payload probe.
- Explicit bounded polling, separate agent/sidecar failures, freshness/backoff and120point
  memory histories. Configured sidecar primary never silently falls back to agent/demo.
- Separate actual /live API/UI with independent bearer admin/student roles. Student
  aggregate only; demo cookie never authorizes details. Tokens page-memory only.
- Demo no live config/network. Live actual-only; hybrid separate simulation and actual
  surfaces. Existing Phase7 reports remain simulated, not renamed actual reports.
- Config examples, foreground start, local sidecar packaging/launch/service template,
  per-Pi manual instructions and private non-overwriting monitoring-token helper.
- No schema migration (monitoringv3 preserved), dependency addition or original import.

## Verified checks

- Baseline141Python+98frontendPASS. Final170Python+113frontendPASS (283total), no skips/failures.
- New backend29 tests:kernel parser/unit semantics/CPU guest+iowait/reset/swap/NIC/NFS
  missing/invalid/epoch/scope, sidecar-only read allowlist/root NFS skip, privacy/identity/
  finite values, LiveNfsCollector protocol, counter elapsed, poll/no-fallback/stale/backoff/
  history/mount disappearance/restart, config bounds/demo ignore, bearer roles/hybrid,
  read-only cache API/no DB/network, proxy/redirect/body/JSON controls, sidecar cached GET/
  auth/405, foreground live+hybrid startup and private token-helper path/no-overwrite safety.
- Frontend113PASS:14new live interactions plus1new route case; actual UI/access/no demo
  authority, token/cookies/storage, admin/student, node selection, NFS metadata, chart
  gaps/timestamps, loading/error/retry/logout/deep links. Production build77modulesPASS.
- Real HTTP fixture tests verify live/hybrid foreground startup plus SPA/API on loopback;
  previous default8091/configured-port/occupied-listener/safe lifecycle tests retained.
- Browser1280x900/390x844PASS using actual pi01:1of3 source coverage, actual CPU/RAM/
  thermal/root values, unavailable pi02/pi03, honest NFS catalog unsupported/unavailable,
  native mobile menu and token clearing. Width1265<=1280 and375<=390; no page overflow.
  Application console warnings/errors empty. Viewport reset, temporary tab closed,
  token cleared and owned live foreground preview stopped.
- Local package script PASS, four deployment files prepared under var/sidecar-bundle;
  packaged --help PASS. No transfer/install/enable operation on any Pi.
- Documentation and original-isolation acceptance PASS:482original hashes/status unchanged;
  23new+24modified files confined to monitoring-lab, no removals.

## Actual verification matrix

| Source/check | Verification |
|---|---|
| pi01 existing health/resources identity + normalized adapter | PASS; actual read-only GET and real browser/history evidence |
| pi02 existing agent, checked-in Tailscale + NFS-client LAN addresses | PENDING; connections failed/timed out, no hardware state inferred |
| pi03 existing agent, same two inspected profiles | PENDING; connections failed/timed out |
| Sidecar deployed/running on pi01/pi02/pi03 | PENDING; deliberately not installed |
| Real Pi per-core/swap/uptime/independent NIC/kernel/NFS statistics | PENDING; fixtures/loopback only for Pi wire contract |
| Local Linux sampler | PASS16cores/RAM/uptime/NIC/local root; thermal unavailable, zero NFS mounts observed; local-validation-host only |
| Actual NFS server identity, responsiveness, per-mount RPC/throughput | PENDING; no server assumed or payload probe performed |

Ignored evidence:var/phase-08/hardware-check.json,actual-agent-pi01.json,
local-kernel-snapshot.json,live-desktop.png,live-workers-desktop.png,
nfs-unavailable-desktop.png,live-mobile.png,isolation-audit.json; full test logs in var/.

## Earlier failures and limits

Initial build failed on nullable capabilities check; fixed before build77modulesPASS.
Initial new backend25PASS/1FAIL:privacy test matched the word allocation in a note,
not an exposed field. Correct key assertion; subsequent/final suites PASS.
Browser direct storage inventory unsupported in read-only DOM tooling; unit tests verify
empty local/sessionStorage, native AX/DOM verified cleared token. No failing app check.
Phase6 UI/full engine acceptance still incomplete. No live jobs/cache/recovery/control,
original auth integration, persistent telemetry or automatic install. Source failure/
unknown temperature/NFS metrics remain explicit missing. IPv4 loopback tested; other
transport/deployed namespace/kernel versions require operator verification.

## Exact next action

STOP after Phase8. Optional operator manually installs sidecar in NEW per-Pi directories,
configures independent source tokens/addresses and records PENDING checks before claiming
full hardware coverage. No Phase9 work authorized. No commit/push performed.
Suggested checkpoint:feat(monitoring): add read-only live node and NFS collectors.
Full changed-file manifest and test commands:handovers/phase-08.md.

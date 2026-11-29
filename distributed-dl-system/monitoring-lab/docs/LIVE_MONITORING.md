# Phase8 live node and NFS monitoring

Updated2026-11-21, Asia/Dhaka. Original system stays read-only. No automatic Pi
installation, existing-agent restart, NFS configuration change or ML job operation.

## What was actually inspected and verified

agent/agent.py in the enclosing project defines GET /health and GET /resources.
Health returns node/status; resources supplies aggregate CPU, rounded GiB RAM/root disk,
nullable thermal, timestamp and legacy network rates. No per-core/swap/uptime/NFS API
exists there. current_job/allocation/lease/IP fields are discarded, not exposed/stored.
GET resources blocks for CPU0.2s and updates its shared in-memory network baseline;
read_resources must be explicitly enabled. Legacy network rates remain unavailable in
monitoring because first/missing zeros and caller-dependent windows cannot prove rates.

Actual checks2026-11-21:pi01 health/resources matched identity, normalized adapter evidence
recorded under var/phase-08/. Other address checks and their exact outcomes are recorded
in hardware-check.json; see STATUS/phase-08 handover for final verification matrix.
pi02/pi03 failed on both inspected Tailscale and alternate LAN addresses. Their actual
agent verification remains PENDING. Sidecars have NOT been installed on any Pi;
real Pi sidecar/NFS acceptance PENDING.
A local Linux sampler smoke test is evidence only for local-validation-host, not a Pi.
Source inspection/configuration does not prove current deployment or NFS server placement.

## Mode and authorization boundaries

| Mode | Behavior |
|---|---|
| demo (default) | Does not open source profile or use live credentials; no worker/sidecar connection. Existing simulated dashboards work offline. /live explains disabled sources. |
| live | Only explicitly configured actual sources; /,/nodes,/nodes/:id,/nfs and /live show actual workspace. Other unimplemented live features remain placeholders. Demo data APIs503. |
| hybrid | Separate synthetic dashboards and /live actual workspace. No automatic fill of failed actual sources with demo values. Separate source labels/history and token boundary. |

Live admin/student tokens are independent monitoring grants. Demo identity/cookie or
original website session never authorizes actual data. Token stays in page memory,
never localStorage/sessionStorage/cookie/URL. Clear/reload removes it. Student token
gets fresh aggregate capacity only; node/core/NIC/mount/collector/history details admin.
Original account/session mapping remains absent. Phase9 provides separately authorized owner-only application snapshot APIs; infrastructure tokens never authorize them. See LIVE_APPLICATION_DATA.
All power controls disabled in live/hybrid. Phase6 simulator is now complete for demo use; live/hybrid operations controls remain disabled.

## Run on the laptop (operator actions)

From monitoring-lab, build once using the documented Node/pnpm PATH if needed:

```bash
pnpm --dir frontend build
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python scripts/create_live_token.py var/secrets/live-admin.token
export MONITORING_LIVE_ADMIN_TOKEN="$(cat var/secrets/live-admin.token)"
MONITORING_MODE=live MONITORING_SOURCES=config/live-agents.inspected-example.json ./start_monitoring.sh
```

The token helper creates a NEW0600file under var, refuses overwrite/path escape and
never prints the token. Use a private token manager or that file to enter the token
into the local workspace. Do not paste tokens into URLs or command-line arguments.
Keep token environment variables out of logs. Optional student token:generate a separate
file, export MONITORING_LIVE_STUDENT_TOKEN, add student_token_env to the config.

Use MONITORING_MODE=hybrid for separated demo+actual surfaces. Public bind stays
127.0.0.1 and default port8091; another loopback port is configurable. Stop this
foreground process with Ctrl+C. ./stop_monitoring.sh only owns the existing background
launcher process record; it does not stop a separately run foreground process.
Do not stop a preexisting user's process just to perform tests. No original site needed.

start_monitoring.sh never installs/builds dependencies or deploys anything. It runs
Flask/Waitress and explicitly starts its poller. WSGI factory create_app is deliberately
inert:external WSGI embedding must explicitly manage runtime.start()/close(), otherwise
health says poller not running. API GETs only read the cache; refresh is not an outbound poll.

## Configure endpoints and servers

- config/live-nodes.example.json uses documentation-only192.0.2.* placeholders.
- config/live-agents.inspected-example.json copies current checked-in node addresses,
  not a deployment guarantee. It is not activated by default and contains no secret.
- MONITORING_SOURCES must resolve inside monitoring-lab; file <=16KiB, known schema1.
- Source base URLs require http/https literal IPv4/IPv6 origins, no DNS, credentials,
  path/query/fragment, redirects or proxies. TLS certificates are verified for HTTPS.
- Keep plain HTTP/token sources on the explicitly trusted encrypted/private network;
  an Authorization token alone does not encrypt transport. No external exposure is added.
- Configure agent_url and/or sidecar_url per pi01/pi02/pi03, read_resources true/false,
  selected interface (e.g.eth0). No implicit sum across Ethernet/Wi-Fi/VPN interfaces.
- sidecar_url needs sidecar_token_env pointing to a private environment token. HTTP GET
  paths are fixed:agent /health,/resources; sidecar /v1/snapshot. No control routes.
- servers is an optional map from observed NFS server string to display label. It does
  NOT choose a worker as server or trigger server probes. The NFS server may be a laptop,
  NAS, Pi or other host; discovered mount metadata remains authoritative for display.

Example node addition after manual sidecar setup (edit operator-owned config):

```json
{
  "id":"pi01",
  "agent_url":"http://192.0.2.11:5000",
  "read_resources":false,
  "sidecar_url":"http://192.0.2.11:8092",
  "sidecar_token_env":"MONITORING_PI01_SIDECAR_TOKEN",
  "interface":"eth0"
}
```

When a sidecar is configured it is the primary resource source. Its failure retains
stale sidecar observations, never silently switches to agent/demo. Agent health can
remain independently fresh. Agent-only nodes provide their supported subset; others null.

## Optional sidecar on pi01, pi02 and pi03 (manual only)

Requires Linux/Python3.10+ standard library, no pip/Flask/psutil requirement. The sidecar
is independent of existing agents and listens on8092 by default, not5000/8091.
First prepare artifacts locally:

```bash
./scripts/package_sidecar.sh
```

This only creates var/sidecar-bundle in monitoring-lab. It refuses to overwrite an
existing bundle; review/move it manually before repackaging. No SSH/SCP/systemctl is run.
Manually transfer that directory to a NEW location on each chosen Pi using your usual
operator-approved file transfer; do not overwrite the original project or agent files.

On EACH Pi, in its new sidecar directory, manually provision a private unique token:

```bash
umask 077
python3 -c 'import secrets; f=open("sidecar.token","x"); f.write(secrets.token_urlsafe(32)+"\n"); f.close()'
```

Use that same node-specific token in the laptop's sidecar_token_env. Do not reuse the
monitoring admin token. Commands below are templates:replace PRIVATE_PI_ADDRESS with
that Pi's reachable trusted-network IP, never assume the interface name or NFS server:

| Host | Foreground command in sidecar directory |
|---|---|
| pi01 | ./run_sidecar.sh --node-id pi01 --bind PRIVATE_PI_ADDRESS --port 8092 --token-file sidecar.token |
| pi02 | ./run_sidecar.sh --node-id pi02 --bind PRIVATE_PI_ADDRESS --port 8092 --token-file sidecar.token |
| pi03 | ./run_sidecar.sh --node-id pi03 --bind PRIVATE_PI_ADDRESS --port 8092 --token-file sidecar.token |

Default bind127.0.0.1 is local-only, so remote laptop
collection requires an explicitly chosen reachable private bind or separately managed
authorized tunnel. Do not change the existing worker agent or its port/service.

Optional monitoring-sidecar.service.example is a NEW user service template. Manually
edit absolute paths/node/private bind before choosing to enable it. No installer enables
it automatically. Filesystem sandbox directives can change mount namespace; do not add
them without verifying visibility of the real host's NFS mounts. Avoid containers/private
mount namespaces unless their observed scope is deliberately wanted. No root needed for
normal proc/sysfs statistics; missing permission/sensors becomes unavailable, not sudo.

## Metrics and NFS semantics

Sampler reads bounded /proc/stat,/proc/meminfo,/proc/uptime,/proc/net/dev,
/proc/self/mountinfo,/proc/self/mountstats,boot_id,mount namespace and CPU thermal sysfs.
statvfs only confirmed local filesystem root; no statvfs/open/read/access test on NFS
payload or mount path. Never mount/unmount or invoke nfsstat/reboot/relay commands.

CPU delta excludes already-accounted guest/guest_nice, treats idle+iowait as idle;
iowait decreases/other counter reset ->null. First sample no usage/rate baseline.
RAM used=MemTotal-MemAvailable (not legacy psutil.used); swap0total utilization null.
Root disk used=blocks-bfree, reserved space separate via available bytes. NFS-root disk
is skipped. Thermal selects recognized CPU-zone types, missing unavailable. Per-NIC
RX/TX delta*8/monotonic elapsed, reset/gap null. No NIC-wide NFS throughput label.

NFS mountinfo identifies mount/namespace/root/source; mountstats1.0/1.1 only. Server
READ/WRITE payload bytes are bytes counters4/5 (zero-based), never application normal/
direct bytes, RPC protocol overhead or NIC bytes. Completed RPC op/transmission counters
share cohort; extra retransmissions=transmissions-ops. RTT emitted in cumulative ms is
normalized to microseconds before delta/operation-count mean. Ratio=extra/all transmissions,
which differs from tools using extra/operations. Zero denominator ->null. Per-mount only;
shared-superblock/bind alias counters never summed as a total. Unsupported/malformed/missing
counters stay null, never guessed. No NFS server-side metrics inferred.

Epoch includes sampler process, boot, namespace, mount ID/root/device, remount age regression
and RPC operation cohort. Delta elapsed uses remote monotonic timestamps, not request timing
or wall-clock drift. Mount disappearance becomes not_observed, not proof server failure.
Mount presence is metadata; io_health=not_probed. Failed catalog makes retained mount
state unknown; a successful empty catalog is different.
Sampler namespace must match the namespace of the worker mounts being observed.

Poll interval5–60s(default10), HTTP timeout0.1–3s(default2), freshness>=2interval and<=300s.
Max3node polling tasks; each source independent exponential backoff capped60s. Proxies/
redirects off. Body<=512KiB, single-read timeout plus absolute loop deadline (~2timeout
worst-case per GET), no retries inside a poll. Source timestamp too old/future ->stale/
clock-skew error. Repeated cached capture does not renew heartbeat freshness. No power claim.
Max32NFS mounts/node, max64NICs,1024cores,120history samples per source/entity/metric;
old mount state evicted after32. All histories process-memory only, gaps on failure,
no restart backfill. Bounds protect the monitoring laptop; no SQLite schema migration.

## Verification before calling a Pi live

1. Confirm worker identity matches configured piXX. GET health/resources only, no jobs API.
2. Confirm sidecar identity/source/actual timestamp, CPU first-baseline gap then samples.
3. Verify CPU/memory/uptime/thermal/local disk/NIC units against safe local observations.
4. Compare mount namespace/catalog with worker NFS mounts; no test-file/payload reads.
5. Observe two captures:correct per-mount counter deltas, reset/missing gaps and RPC units.
6. Record exact commands/results. Hardware unavailable/uninstalled checks stay PENDING.

References for semantics, not a claim of deployed support:
[Linux procfs](https://docs.kernel.org/filesystems/proc.html),
[Linux NFS byte counter definitions](https://raw.githubusercontent.com/torvalds/linux/master/include/linux/nfs_iostat.h),
[Linux completed RPC accounting](https://raw.githubusercontent.com/torvalds/linux/master/net/sunrpc/stats.c),
[nfs-utils mountstats reference](https://raw.githubusercontent.com/linux-nfs/nfs-utils/master/tools/mountstats/mountstats.py).


## Phase10 hardening follow-up — 2026-11-29

Main Host allowlist ignores forwarded host; tokens now visible ASCII only. Sidecar CLI
refuses wildcard/multicast binding; default remains localhost and explicit unicast address
is an operator-only deployment choice. No sidecar installation performed. Poll runtime
skips executor creation when all sources await next_poll; intervals/backoff unchanged.
Local-only performance/loopback failure evidence in TEST_RESULTS is not Pi overhead.
See DEPLOYMENT/INTEGRATION_GUIDE before any separately authorized network exposure.

# Standalone deployment and operations

Updated2026-11-29, Asia/Dhaka. Instructions, not an installed system service, original
website integration, public deployment or Pi installation. Tested local Linux only.

## Install and build (inside monitoring-lab only)

Python3.12+, Node22.12+, pnpm11.25.0. Existing independent .venv/frontend dependencies
were used for Phase10 checks; no parent environment imported. Initial installation needs
internet, built demo does not. Use the existing locks; no automatic dependency installation
on startup. All caches/temp/build/DB/evidence must remain inside monitoring-lab.

```bash
python3 -m venv .venv
mkdir -p .cache/tmp
PIP_CACHE_DIR="$PWD/.cache/pip" TMPDIR="$PWD/.cache/tmp" \
  .venv/bin/python -m pip install -r requirements.lock.txt
cd frontend
pnpm install --frozen-lockfile --ignore-scripts --config.stateDir="$PWD/../.cache/pnpm/state"
cd ..
pnpm --dir frontend build
```

Host runtime PATH/PNPM_BIN overrides for this workspace are in README/HANDOFF; do not
change global package caches or shell profiles. Linux /proc is required by owned lifecycle
checks/performance script. Other OS deployment has not been verified.

## Default offline demonstration

```bash
./start_demo.sh
# http://127.0.0.1:8091
./stop_monitoring.sh
```

start_demo forces demo, builds assets and owns a PID/start-identity record. It never
installs packages or contacts Pis. --no-build uses existing dist. Occupied port fails
without signaling its listener. Stop helper signals only its recorded monitoring process,
never kills by port/name and never SIGKILL. Do not stop another user's running instance.

Optional local .env starts with MONITORING_MODE=demo,MONITORING_BIND=127.0.0.1,
MONITORING_PORT=8091. MONITORING_DATABASE defaults var/<mode>/monitoring.sqlite3;
choose distinct same-project DBs for demo/live/hybrid. A DB's mode/checksum/schema is
verified at startup, not repaired or silently reassigned. Session keys beside DB are0600;
restrict var/config to operator access. Separate ports share same-host cookies because
cookies do not isolate by port; mode-bound checks rebootstrap as demo student on mismatch.

## Explicit live/hybrid

After configuring independent source tokens/profiles (never commit them):

```bash
MONITORING_MODE=live MONITORING_SOURCES=config/live-nodes.local.json ./start_monitoring.sh
# Or MONITORING_MODE=hybrid with the same independent source config.
```

Foreground owns its process; stop in its terminal with Ctrl+C. stop_monitoring.sh only
owns the background demo-launcher record. No source profile means no live polling.
Original website/Pis need not exist to start; missing sources remain unavailable.
All monitoring binds remain loopback; Host restricted to loopback/local configured bind,
Forwarded headers not trusted. No installed reverse proxy/TLS/public exposure/service unit.
See LIVE_MONITORING for fixed GET origins/paths, per-source backoff/timeouts, optional
sidecar manual instructions and unverified Pi checks. Sidecar CLI default127.0.0.1:8092,
explicit unicast bind only (wildcard/multicast refused), private bearer token file required.
No Pi install/restart/SSH/configuration is performed by deployment/packaging scripts.
Remote sidecar HTTP needs a separately approved protected network/firewall; bearer alone
does not encrypt traffic. HTTPS source URLs verify TLS. Never bypass certificate checks.

Application metrics separately require verified owner authorization and coherent operator
snapshots; see LIVE_APPLICATION_DATA. Neither infrastructure bearer nor demo identity
unlocks private jobs/cache. Default private endpoints stay503closed. Hybrid shows synthetic
pages and a distinct /live actual source workspace; failures never become demo values.

## Backup, restart and preservation

Monitoring DB contains experiment records, alert lifecycle/config and local simulator
history. No automatic pruning/log rotation. Inspect disk growth; do not delete records
as a Phase10 shortcut. Live resource/NFS120point histories are volatile process memory;
demo history is deterministic replay. Neither is saved in SQLite or recoverable from DB backup.

New backup helper accepts only recognized monitoring schema3/mode DBs under var, creates
a fresh0600 .sqlite3 output under var, uses SQLite's consistent backup API and checks
integrity. It refuses overwrite, original paths, hardlinked sources and unknown schemas.
Failure can leave a new incomplete output; never restore it. It does not backup session
keys, owner secrets, source snapshots, static assets or volatile samples.

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python scripts/backup_monitoring.py \
  --database var/demo/monitoring.sqlite3 \
  --output var/backups/demo-2026-11-29.sqlite3
```

Use a unique output filename. The helper was verified using disposable monitoring DBs;
no backup of your preexisting data or original database was performed in Phase10.
For restore/release rollback, first stop only your independent monitor. Keep existing DB
and backup untouched, choose a **new** var path containing a copy of the verified backup,
then set MONITORING_DATABASE to that new same-mode path and start the matching release.
Validate health/schema/mode and expected records before use; keep old paths as rollback.
Session key can be regenerated at the new path (demo sessions expire); no original key copy.
Current migration checksums reject unsupported versions; no automatic schema downgrade.

Future persistent live history requires a separate monitoring migration, owner-aware schema,
retention limits, counter-epoch/lineage preservation and tested restore/downsampling. It
is not enabled by the backup script, DB path, or Phase10 integration guide.

## Validation and operation

```bash
pnpm --dir frontend build
pnpm --dir frontend test
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m unittest discover -s tests -v
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python scripts/measure_monitoring.py
```

Run lifecycle tests only when no preexisting monitoring instance owns their tested port;
tests refuse interfering with other listeners. Network permission needed for local loopback
fixtures; they never contact Pis/original services. Measurement script creates/terminates
only its own fresh child processes/DBs under var/phase-10/performance, uses three deliberately
unavailable127.0.0.1 sources and a local read-only sampler, never a real Pi benchmark.
Latest JSON and logs stay under var/phase-10. Results/limits:TEST_RESULTS and LIMITATIONS.

Log var/monitoring.log and runtime var directories have no automatic retention; archive
within an approved monitoring-only operations policy. Never expose this workspace as a
static webroot: Flask serves only compiled assets/index, not configs/var/.env/source files.
CSP forbids framing and wildcard credentialed CORS is absent. No remote-control endpoints.


## Phase6 demonstration — 2026-11-29 resumed completion

Start default demo normally, choose **Demo administrator**, then open /recovery or /power.
SIMULATED actions persist only monitoring-local evidence. Open /alerts, select a scenario
and Evaluate SIMULATED scenario; default3steps satisfies20svalid duration. Configure all8
rules,filter/acknowledge/view local history. Healthy3steps clears conditions after duration;
missing/stale does not resolve active alerts. No actual power or ESP32 status is inferred.
Live/hybrid controls and operations simulation stay disabled, not an alternative power API.
Rule configs/ack/history and recovery records survive normal monitoring restart in same DB.
No schema/dependency change; backup3 continues preserving these existing own-DB tables.

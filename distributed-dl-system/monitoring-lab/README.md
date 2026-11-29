# Monitoring Lab

Independent DL Cluster monitoring application. Phases2–5 implement functional **demo**
Cluster Overview, Pi Node Inspector, NFS Storage, Cache Explorer, Jobs & Training and Scheduler Decisions dashboards, deterministic backend
metrics, shared charts/cards, history, offline/stale/missing states and synthetic
student/admin identities. No original website, Raspberry Pi, NFS, broker or hardware is used.
Phase7 adds Experiments/Reports and CSV/JSON exchange. Resumed Phase6 completes demo
Recovery/Power and Alerts/Notifications UI and full acceptance. Phase8 adds independent read-only live node/NFS
adapters and bearer roles; original-account/job integration remains unimplemented.

## Requirements and install

Linux, Python 3.12+, Node.js 22.12+ (tested with 24.22.3), pnpm 11.25.0.
Run every command below from `monitoring-lab/` unless another directory is shown.
Internet is needed for the initial dependency install, not for running the built demo.

```bash
python3 -m venv .venv
mkdir -p .cache/tmp
PIP_CACHE_DIR="$PWD/.cache/pip" TMPDIR="$PWD/.cache/tmp" \
  .venv/bin/python -m pip install -r requirements.lock.txt
cd frontend
pnpm install --frozen-lockfile --ignore-scripts --config.stateDir="$PWD/../.cache/pnpm/state"
cd ..
```

`requirements.txt` pins direct service dependencies; `requirements.lock.txt` pins
their complete resolved environment. `frontend/pnpm-lock.yaml` locks JavaScript
dependencies. pnpm 11 reads cache/store settings from `pnpm-workspace.yaml`;
package files, Python environment, build output and runtime data stay in this project.
No original-project environment or packages are imported.

Optional configuration: copy `.env.example` to `.env` inside this project. Environment
variables override `.env`; defaults are:

```dotenv
MONITORING_MODE=demo
MONITORING_BIND=127.0.0.1
MONITORING_PORT=8091
```

## Start and stop

```bash
./start_demo.sh
# Open http://127.0.0.1:8091
./stop_monitoring.sh
```

Start builds the frontend, launches Waitress in the background, and waits for the
local health API. It forces demo mode even if `.env` or the shell specifies live.
For a previously built frontend use `./start_demo.sh --no-build`. Startup never
installs dependencies. Log: `var/monitoring.log`; process record: `var/run/service.json`.
The stop helper verifies PID start identity and the monitoring module before sending
SIGTERM. It never kills a process by port/name, restarts original services or sends
SIGKILL. An occupied port fails with no signal sent to its owner.

To choose another loopback port:

```bash
MONITORING_PORT=8191 ./start_demo.sh
```

For a foreground service, including an explicitly selected live configuration:

```bash
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=backend \
  MONITORING_MODE=live .venv/bin/python -m monitoring
```

Live/hybrid enable only explicitly configured Phase8 sources; no configuration means
no polling. Demo always disables actual sources. All modes remain
loopback-only. Default SQLite files are `var/demo/monitoring.sqlite3` and
`var/live/monitoring.sqlite3`. `MONITORING_DATABASE` may choose a `.db`/`.sqlite3`
file inside monitoring-lab only; crossing modes with the same DB is rejected.
Monitoring schema migrations v1–v3 are installed transactionally; unknown schemas fail without repair.
Stop a foreground process in its own terminal with Ctrl+C; stop_monitoring.sh owns
only the background instance it recorded.

## Pages and APIs

| Page | Browser route |
|---|---|
| Experiments | `/experiments` |
| Reports | `/reports` |
| Overview | `/` |
| Worker nodes | `/nodes` |
| Training jobs | `/jobs` |
| Scheduler | `/scheduler` |
| Checkpoints | `/checkpoints` |
| Fault recovery | `/recovery` |
| Cache registry | `/cache` |
| NFS storage | `/nfs` |
| ESP32 recovery | `/power` |
| Settings | `/settings` |

The Overview, Worker nodes, NFS storage, Cache registry, Training jobs and Scheduler pages are functional in demo mode. The other four
page routes remain honest placeholders. `/nodes/pi01`, `/nodes/pi02`, `/nodes/pi03`
open a worker directly; `?range=15m|1h|6h|24h&tab=overview|resources|processes|storage|network|nfs|jobs|logs`
preserves inspector choices. Navigation and direct-link refresh work.

The backend replay intentionally includes fresh pi01, online-but-stale pi02
(90-second-old readings and missing temperature), and offline pi03 (current metrics
null, historical reporting gap). These are **synthetic scenarios**, not observations
of your Pis. All metric samples carry simulated origin, source, units and times.
Cluster summaries use fresh coverage only (1/3), excluding stale/offline workers.
Offline is not a power-state sensor; mounted NFS metadata does not prove I/O.

Time ranges request bounded history from Flask. Chart paths retain missing-data
gaps, with native hover tooltips, keyboard sample sliders and accessible data tables.
Refresh requests a coherent backend snapshot; optional automatic refresh polls
visible pages every 15 seconds. Snapshots advance in 5-second clock buckets, so
refreshing twice within a bucket intentionally returns the same demo measurements.

The default synthetic identity is Demo student. Its jobs/counts/events are filtered
by demo owner. Use **Demo identity → Demo administrator** explicitly to inspect
Processes, Storage, NFS Mounts and Logs. Demo peer demonstrates a different owner.
These fixed demonstration identities do not use passwords or original accounts;
they are unavailable in live mode. CSRF tokens, signed mode-bound cookies and
server-side role filtering protect the demo boundary. This is not production login.

Implemented public endpoints: GET `/api/monitoring/v1/health`, `/capabilities`,
`/auth/session`. Demo-session endpoints: `/overview`, `/nodes`, `/nodes/<id>`,
`/metrics/latest`, `/metrics/history`; POST `/auth/login` and `/auth/logout` require
CSRF. All use the versioned JSON envelope. Live data calls return SOURCE_UNAVAILABLE;
no simulated fallback is supplied in live mode. Other proposed APIs stay unimplemented.
Admin-only NFS endpoints are `/admin/nfs`, `/admin/nfs/history` and `/admin/nfs/schema`.
See [API contract](docs/API_CONTRACT.md) for parameters and response shapes.

For NFS, open `/nfs` and explicitly select **Demo administrator**. Use the scenario
selector for healthy, slow-server, retry-spike, unavailable-mount, missing-RPC and
counter-reset fixtures. Select a topology client/mount or use worker/mount/state
filters; Clear mount filters resets the selection. Choose15m/1h/6h/24h and Refresh
NFS for a matching backend snapshot/history. Filters survive direct-link reload.
This independent NFS replay does not establish worker health in the cluster replay.
The server card contains topology metadata only and is always Not measured.

READ/WRITE charts use per-mount NFS payload counter deltas, never Ethernet traffic.
Rates use actual elapsed windows; reset/missing samples stay gaps. RTT is weighted
by RPC observations; retry fraction is extra/all transmissions, differing from
nfsiostat's extras/operations percentage. Units, tooltips, coverage and accessible
tables are included. Three read-only inputs show zero writes; a synthetic writable
scratch mount demonstrates write rates. No filesystem is mounted, read or written.
The collector interface has **no live implementation**; history is served, not stored.

```bash
curl --noproxy '*' http://127.0.0.1:8091/api/monitoring/v1/health
curl --noproxy '*' http://127.0.0.1:8091/api/monitoring/v1/capabilities
```

## Cache Explorer demo

Open `/cache`, explicitly select **Demo administrator**, then choose Application
Dataset Cache or Linux FS-Cache Statistics. The default502MB dataset is502MB on
pi01,500MB on pi02 and0MB on pi03, proven using500MB+2MB files. Select a locality
matrix cell to open `/cache/datasets/demo-502?worker_id=pi02`; inspect files/chunks,
local/remote logical demand and one-full-reuse savings estimates. Search filters
list/matrix only; worker storage remains the full inventory.

Scenarios include verified chunks, missing metadata, eviction, registry unavailable
and stale inventory. Unknown metadata stays unavailable with separate proven lower
bounds. Shared content/aliases and overlapping chunks are counted once. Three layer
provenance labels remain separate; physical cache allocation is not measured and
no storage/savings total adds cache layers. FS-Cache I/O counters are not hits/misses.
An unavailable application registry leaves FS-Cache fixtures independently visible.
All values are simulated; no kernel/cache/Pi source is read or changed.

Admin APIs: GET `/api/monitoring/v1/admin/cache` and `/admin/cache/datasets/<id>`.
Only CacheRegistryAdapter's demo implementation exists. See API_CONTRACT for bounds,
evidence rules, provenance and failure handling. Refresh is manual, telemetry is not persisted.

## Jobs & Training and Scheduler demo

Open `/jobs` as Demo student for your own running, queued and completed examples.
Select Image classifier for progress, attempt/rank selection, five history charts,
checkpoint/recovery timelines and bounded log level/search controls. The recovery
fixture separates copied metadata from confirmed model/optimizer restoration; no
physical fault-to-detection latency is invented. Attempts never join across a reset.

Explicitly choose **Demo administrator** or Demo peer to inspect the3-worker DDP
job. Rank0 maps to pi02, rank1 to pi01, rank2 to pi03. Rank2 has no structured training
instrumentation: group throughput stays unavailable, while instrumented ranks can be
selected. Coordinator loss/accuracy/progress are labeled; synchronization metrics
remain unavailable. A2/3 checkpoint candidate is not a committed recovery source.

Open `/scheduler` as Demo administrator for recorded synthetic decision history,
job filters, candidates, selected workers, constraints, application-cache locality,
transfer estimates and recorded reasons. decision-104 intentionally has missing trace
information; no historical explanation is reconstructed. Estimates assume one full
copy per selected worker, not wire traffic. All source values/scenarios are deterministic;
no real job or decision is read, submitted, changed or re-evaluated. Use Refresh analytics
for a new replay snapshot; direct job links preserve attempt/rank/scenario selections.
New API paths and authorization/bounds are documented in API_CONTRACT.

## Development and verification

For Vite hot reload, run the backend in one terminal and `pnpm dev` from `frontend/`
in another. Vite binds only `127.0.0.1:5173` and proxies `/api` to loopback port
8091 (or the shell's `MONITORING_PORT`). The same-origin built application uses
8091; Vite is development-only. An `.env` port change also needs exporting to the
Vite terminal. The API, not Vite environment guesses, supplies the mode indicator. No frontend random data is generated.

```bash
cd frontend
pnpm build
pnpm test
cd ..
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m unittest discover -s tests -v
```

Build before Python routing/lifecycle tests. Lifecycle tests briefly use localhost
8091 and another free local port, verify default startup/build/API/deep links,
duplicate launch, immediate restart, occupied-port behavior and safe stopping.
Stop your own running monitoring background instance before running those tests;
the suite refuses to replace a pre-existing instance. Tests require local socket
permission and keep disposable databases under `var/tests/`. No original tests,
databases, network endpoints, broker, mounts or workers are used.

If Node/pnpm are bundled by the Codex host instead of on PATH, this environment used:

```bash
export PATH="/home/rana/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin:$PATH"
export PNPM_BIN=/home/rana/.cache/codex-runtimes/codex-primary-runtime/dependencies/bin/fallback/pnpm
# Use "$PNPM_BIN" in place of pnpm in frontend commands.
```

The source does not hardcode those host paths. Setup does not commit/push or deploy.
Before continuing read [AGENTS](AGENTS.md), [HANDOFF](docs/HANDOFF.md) and
[Phase 7 handover](docs/handovers/phase-07.md). Stop after the assigned phase.

Implementation references: [Vite setup](https://vite.dev/guide/),
[Flask application factories](https://flask.palletsprojects.com/en/stable/patterns/appfactories/),
[Flask error handling](https://flask.palletsprojects.com/en/stable/errorhandling/) and
[pnpm configuration](https://pnpm.io/settings).

## Phase7 — Experiments and Reports

Open `/experiments` for twelve **SIMULATED** runs (three per strategy), repeated-run
line/bar charts, means/sample SD/counts and conservative percentage comparisons.
Origin selector separates user-reported, unverified inputs. Students see owned records;
Demo administrator sees all. Dataset/version/workload/protocol/workers/network must
match. Cache/strategy are disclosed treatments; mixed cache conditions within one
strategy invalidate pooling. Missing metrics, incomplete coverage or zero baseline
suppress improvements. Repeated-run order is not elapsed training time or significance.

Create records using the expandable form, or copy and fill
[JSON template](examples/experiment-template.json) /
[CSV template](examples/experiment-template.csv), then use Import CSV or JSON.
Templates intentionally contain no result values. Replace metadata and use your own
unique run_key, timestamp with timezone and `origin=user_reported`. No measurement is
verified by this app. Durations are seconds, exact bytes are integers, throughput is
samples/second across the training group; total execution includes preparation.
Leave unknown measurements null (CSV empty), never guess. Exact schema and limits:
[API contract](docs/API_CONTRACT.md#current-phase7-contract--2026-11-20).

Imports <=64KiB/100 records, UTF-8 CSV or JSON `{"records":[...]}`; whole-batch validation,
no partial writes. Existing owner/run keys return409, preventing duplicated multi-run
statistics. Record export CSV/JSON round-trips these fields; formula-leading CSV text
is reversibly quoted. Simulated exports remain simulated and cannot be re-imported as
user observations. Records are immutable; no original cache/job/scheduler writes occur.

Open `/reports` for Cluster performance, NFS performance, Cache efficiency, Job execution,
Fault recovery, Experiment comparison and Alerts. Students access owned job/experiment
reports; infrastructure requires explicit Demo administrator. Reports/downloads are
**SIMULATED · DEMO REPORT**; submitted inputs retain `user_reported` provenance per row.
CSV/JSON exports include source, units, timestamp, null/quality and caveats. PDF omitted.
Replay snapshot fixes synthetic metrics; downloads regenerate current experiment/alert
records rather than retaining an immutable report history. Alerts may be empty because
no simulation evaluation was recorded; that does not mean healthy real workers.

SQLite v1/v2 monitoring stores upgrade transactionally to v3 on startup; original
schemas/DBs never touched. Live routes still fail closed; no Pis needed. The interrupted
Phase6 recovery/alerts backend is retained, but its UI/full acceptance remain incomplete.
See [Phase7 handover](docs/handovers/phase-07.md) and [recovered Phase6](docs/handovers/phase-06.md).
STOP after Phase7; do not start Phase8 or silently finish Phase6.

## Phase8 — Live node and NFS monitoring

See [LIVE_MONITORING](docs/LIVE_MONITORING.md) for source configuration, independent
admin/student tokens, live/hybrid startup, per-node installation instructions, metric
semantics/bounds and pending hardware verification. Default demo still opens no live
connections. /live is a separate actual-source workspace; demo identity never authorizes it.

Read-only agent adapters and optional stdlib Linux sidecar provide supported metrics,
explicit missing/stale states, collector health and bounded process-memory history.
NFS uses per-mount payload/RPC counters and monotonic deltas, never Ethernet traffic.
No server Pi is assumed; server addresses/labels and worker URLs configurable.

```bash
# Prepare local artifacts only. Does NOT install anything on Pis.
./scripts/package_sidecar.sh
# Optional foreground mode after configuring sources/tokens:
MONITORING_MODE=live MONITORING_SOURCES=config/live-agents.inspected-example.json ./start_monitoring.sh
```

pi01 existing health/resources adapter verified; Pi02/Pi03 checks and ALL Pi sidecar/NFS
verification remain PENDING. No Pi installation/restart, NFS change or job interruption.
See [Phase8 handover](docs/handovers/phase-08.md). STOP after Phase8; Phase6 remains incomplete.


## Phase9 — Read-only live application adapters

See [Live Application Data](docs/LIVE_APPLICATION_DATA.md) for authorization, supported
source formats, coherent snapshot publication and unavailable instrumentation.
New GET APIs under `/api/monitoring/v1/live/application` expose exact-owner datasets/
cache coverage, jobs/ranks/attempts, final summaries/available epoch history, checkpoint
journal records and recovery headers. Scheduler history/reasons, real chunk proof,
cache lookup hit counts and synchronization latency remain NOT_INSTRUMENTED.

Default closed: no actual application owner grants/snapshots were supplied. Neither
Demo administrator nor Phase8 infrastructure tokens authorize private job/cache data.
Explicit expiring owner grants and monitoring-local sealed snapshots are required.
No original database is opened, migrated or copied by this application; no job paths,
pickles or arbitrary logs are read. New publications appear on the next authorized GET.
Existing website, jobs, cache, schemas, Pis and original auth remain unchanged.

No new UI/report integration in this adapter phase. Existing demo pages/exports stay
simulated; use the documented API client workflow for actual authorized snapshots.
[Phase9 handover](docs/handovers/phase-09.md). STOP after Phase9; Phase6 remains incomplete.


## Phase10 — Final hardening and integration readiness

Read [deployment](docs/DEPLOYMENT.md), [test/performance evidence](docs/TEST_RESULTS.md),
[feature readiness and limits](docs/LIMITATIONS.md), and [future integration guide](docs/INTEGRATION_GUIDE.md).
All original10routes plus3added routes tested; /checkpoints,/recovery,/power,/settings
remain placeholders, alerts/recovery backend only. Phase6 remains IN_PROGRESS.

Hardening keeps loopback/Host/auth/owner/CSRF/read-only/control boundaries; observation
GETs avoid write reservations, waiting sources skip worker threads, bounded synthetic
history negotiates gzip and collapsed chart tables avoid hidden-row rendering. No schema
migration or actual website integration. scripts/backup_monitoring.py supports fresh
recognized own-DB backups; scripts/measure_monitoring.py measures only local fixture
processes/local sampler, never real Pi overhead. Live120point history is volatile and
not included in SQLite backup; persistent own records/logs have no auto-pruning.

No Pi deployment or original changes. Actual private auth/snapshots, real Pi sidecars/NFS,
SSO/prefix/embed/proxy/public network integration still require separate work/verification.
[Phase10 handover](docs/handovers/phase-10.md). STOP after this phase; never auto commit/push.


## Completed Phase6 — Recovery, Power and Alerts

Choose **Demo administrator** and open `/recovery` or `/power` for separate node/agent/
ESP32/simulated-power signals, failure/checkpoint/recovery/migration timelines and clearly
SIMULATED actions. No real reboot, relay or ESP32 command exists. Electrical power unknown.

Open `/alerts` for all8threshold rules, explicit deterministic scenario evaluations,
status/severity/rule/entity/ack filters, pending durations, acknowledgment, local history
and notification counts. Default3steps advances30simulated seconds, not wall time. Rule
edits use revision conflict checks; configuration change is not health recovery. All
records/configs persist in monitoring SQLite. Local inbox only, no external notifications.
Live/hybrid views show disabled controls and fetch no simulated operations. No actual
source fallback or original website changes. Phase6 COMPLETE_VERIFIED; only dedicated
/checkpoints and /settings remain unrelated placeholders. [Current Phase6 handover](docs/handovers/phase-06.md).

# Limitations and feature readiness

Updated2026-11-29, Asia/Dhaka. Readiness means a tested standalone surface/adapter and
a documented integration boundary, **not** permission to integrate or proof of real hardware.
Phase6 resumed completion is COMPLETE_VERIFIED after Phase10 review. /recovery and /power
are functional demo workspaces; /alerts is implemented. Only /checkpoints and /settings
remain placeholders. No original files changed. Older review references are historical.

| Feature | Demo | Live | Integration Ready |
|---|---|---|---|
| Independent startup/shell/routing | Verified offline on8091 | Verified startup even with unavailable nodes | Standalone link boundary; host/proxy/auth work pending |
| Cluster Overview | Functional synthetic replay | Node/NFS actual workspace, missing sources truthful | Conditional:source access/auth/network verification |
| Pi Node Inspector | Eight functional demo tabs | Supported resources only; processes/logs/jobs not added here | Partial:hardware/profile/permissions pending |
| Jobs & Training | Functional single/DDP/details/history/logs | Owner-scoped snapshot API; no actual UI | API boundary only; auth/publication/instrumentation pending |
| Scheduler Decisions | Functional synthetic recorded traces | NOT_INSTRUMENTED durable owner/job history/reasons | No actual scheduler history to integrate |
| Checkpoints | Dedicated /checkpoints placeholder; timeline inside Jobs | Owner-scoped safe publication-journal API | Partial API only; commit != restore |
| Recovery & Power | Functional signals/cards/timelines/actions, demo-admin only | Safe disabled UI; owner recovery headers separately available | Demo workspace ready; real power integration deliberately absent |
| Alerts & Notifications | Functional8rules/editor/evaluator/filters/ack/history/local inbox | Safe disabled UI; no live evaluator or external delivery | Demo workflow ready; actual alert integration pending |
| Application Dataset Cache | Functional whole-file/verified-chunk scenarios | Whole-file snapshot proof only; default closed | API only; owner/current epoch/snapshot pipeline pending |
| Linux FS-Cache | Independent simulated statistics | No live FS-Cache parser/hit exporter | No live layer integration |
| NFS Storage | Functional topology/table/6charts/reset/missing scenarios | Per-mount sidecar adapters; no server counters/health probe | Conditional:manual sidecar/config/hardware verification |
| ESP32 remote recovery | /power functional simulated cards/recovery alias; actual ESP32 unknown | No actual ESP32/control transport; controls disabled | Demo only; no electrical power or relay authority |
| Settings | /settings placeholder | Startup operator profiles only | No settings UI/remote configuration |
| Experiments | Persistent records,imports,comparisons; submitted results unverified | No live experiment runner/automatic benchmark import | Demo workflow only; actual result protocol pending |
| Reports & exports | Seven SIMULATED types,CSV/JSON | No actual report renderer/export integration | Demo exports only; real owner/source reporting pending |
| Live monitoring workspace | Explicitly disabled in demo | Functional actual-source view; unavailable/backoff/quality/auth tested | Separate origin ready conditionally; embedding/SSO not installed |
| History and backup | Replay + persistent own experiment/alert/simulator records |120points/key volatile, resets on restart | Own DB backup tested; persistent live history deferred |

## Live verification and instrumentation

Phase8 historical pi01 agent check PASS on2026-11-21, not a current health claim. Pi02/pi03
were unreachable; all Pi sidecar/NFS/per-core/swap/NIC deployment acceptance remains
PENDING. Phase10 contacted no Pi or original service; it tested loopback failures and
local sampler only. Raspberry Pi CPU/RAM/collector overhead NOT RUN; laptop timings are
not Pi estimates. Server host identity, NFS I/O responsiveness and electrical state unknown.

No authorized real application snapshots/grants provided. Actual deployed schema, owner
mapping/ACL, backup coherence, controller epoch and private production verification NOT RUN.
Default closed is required; static source/fixture success is not a real experimental result.

NOT_INSTRUMENTED fields include real chunk proof, cache lookup hits/misses/ratio, eviction
object/cause history, synchronization latency and durable owner/job-bound scheduler reasons.
Final summaries are not time history; supported epoch log has no sample timestamp/attempt.
DDP final-loop samples/sec is per-rank only, not full-group throughput or pure compute.
See LIVE_APPLICATION_DATA for exact future instrumentation; none added to original project.

## Retention, scale and performance

SQLite schema3 stores experiments and alert/simulator lifecycle/config only. Persistent
records and launcher logs have no pruning/rotation. Query/import bounds do not cap disk
growth. Experiment query scope bounded1000records, imports100/request; no cursor pagination.
Live histories120points/key are in-process only (roughly20min at10s, less/more with gaps/
backoff); no guaranteed time span or restart backfill. Snapshot readers never persist private
source copies beyond operator files. Backup excludes volatile samples and source snapshots.

Measured24h NFS JSON is~1.91MB decoded; negotiated gzip~85KB wire. Parsing still processes
all decoded samples. Charts preserve all points; lazy collapsed data tables reduce DOM,
not dataset size. No downsampling/streaming/cache added. Linux laptop measurements are
small-sample sequential tests, not latency/load/SLO guarantees. Filesystem reads size-bounded,
not hard wall-time bounded; SQLite progress callback bounds SQL work only. Local SQLite
on NFS is not supported. No broad concurrent load/long-duration soak/dependency CVE audit.

## Security and integration constraints

- Default/main bind loopback only; raw Host validated; forwarded-host ignored. Demo role
  selector passwordless/synthetic, unsuitable for public exposure. No SSO/proxy/TLS/CORS
  credential bridge or prefix mount. CSP frame-ancestors none blocks iframe by design.
- Collector tokens private; sidecar HTTP itself is unencrypted and needs approved protected
  transport/network. No deployments performed. Independent bearer issuance/expiry boundaries
  described in LIVE_MONITORING/LIVE_APPLICATION_DATA; no automatic account provisioning.
- Current application grants are trusted-operator exact-owner, not original-session auth;
  config revocation requires monitoring restart, shared-reader ACL/global admin deferred.
- No command execution in backend/sidecar. Scripts launch only fixed owned monitor/build
  processes. No SSH/MQTT/NFS payload/pickle/control path. Simulator changes own DB only.
- Chart/API/source limits tested, but this is not a penetration-test certification. Preserve
  rate/size/ownership/CSRF checks and do not relax protection to make embedding work.
- Linux lifecycle/runtime/IPv4 loopback tested. IPv6 Host validation tested; an actual IPv6
  listener or other OS deployment not verified.

Future integration must explicitly authorize sidebar/proxy/auth changes and validate rollback,
role/owner/expiry/CSRF, base paths/assets/deep links/exports, real sources and provenance.
See INTEGRATION_GUIDE. No unimplemented feature becomes ready merely because Phase10 review
passes; every row above preserves its individual readiness.

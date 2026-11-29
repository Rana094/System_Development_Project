# Phase09 — Live Application Data Adapters

Updated2026-11-21, Asia/Dhaka.

## Phase objective

Expose supported existing application cache/dataset/job/training/checkpoint/recovery
records through independent read-only owner-scoped adapters; inspect scheduler evidence
without inventing history/reasons. Preserve main project, schemas, auth and instrumentation.
Stop after Phase9. Explicit assignment supersedes the former generic hardening plan.

## Completion status

**COMPLETE_VERIFIED — implementation and source-format fixture acceptance.**
211Python full regression PASS; final41application tests PASS following final cache proof
validation/zero-byte refinement;114frontend PASS; production build/typecheck77modules PASS;
documentation/diff/source-isolation checks PASS. No skips or remaining failed checks.

Actual private production verification **NOT RUN**: no coherent authorized application
snapshots, current controller epoch or verified owner grants supplied. Deployed schemas,
real records, backup coherence and actual identity mapping are unverified. Endpoints
remain closed by default, satisfying the explicit requirement when real auth is unavailable.
No test fixture constitutes a real experimental result or private-source verification.
Phase6 stays IN_PROGRESS; Phase10 NOT_STARTED and not begun.

## Features implemented

- Read-only original text inspection:controller/job_store.py,student_portal.py,
  admin_storage_view.py,recovery_metrics.py,recovery_view.py,dispatcher.py,
  scheduler_metrics.py,job_timing.py; hybrid_storage/registry_schema.py,
  dataset_manifests.py,cache_registry_schema.py,checkpoint_schema.py,
  checkpoint_publication.py; example trainers/reference tiny_cnn_train.py.
  No original import/helper execution or DB connection.
- Verified jobs owner/status/config/timestamps/retry/queue/checkpoint fields,
  attempts/rank mappings; registry immutable artifacts/datasets/manifests/reader ACLs/
  job-input bindings and authenticated cache sessions/full inventories; optional
  checkpoint publication journal and recovery header records; final example summaries,
  timing report and one exact epoch-log format. Current deployments not inferred.
- Key source limitation:job_store opens writable WAL and initializes/migrates; never
  reused. Direct original SQLite mode=ro can still involve WAL/SHM. Only sealed coherent
  operator-published rollback images under monitoring-lab/var accepted, read OS-only,
  stable/hash checked and deserialized into authorized query-only memory SQLite.
  temp_store MEMORY, extension disabled, view/virtual rejection, SQL progress limits.
- Explicit expiring exact-owner grants, independently provisioned by trusted operator
  after actual identity/authorization verification. No global app-admin mapping,
  demo cookie/original session/infra token privilege, owner/path/SQL request override.
  Every child/artifact query checks owned job; cross-owner404. Shared-reader ACL deferred.
- Dataset metadata and unique whole-file cache distribution/locality, canonical digest/
  SQL/object binding, current controller epoch/session/worker/identity/sequence/trust/
  freshness required. Aliases deduped, empty files require verified presence. Stale,
  revoked, disconnected, missing or contradictory inventory yields unknown, not zero.
- Owner-safe job status/metadata/attempt/rank mappings, checkpoint publication fields
  and recovery header timelines. No raw config/error/IP/path/details_json/fences/token,
  arbitrary user logs/predictions, pickle or model/checkpoint payload exposed.
- Explicit bound supported JSON summaries, recorded timing reports and exact per-file
  rank epoch history. Final accuracy fraction→percent, MSE kept separate from loss,
  supported DDP final-loop samples/sec per rank only. No global rate or attempt/time
  inference. Files/attempts/ranks not merged. Commit/copy != trainer restore or power.
- Scheduler diagnostic records are process-local opt-in/global without durable job/time
  binding; scheduler history/reasons NOT_INSTRUMENTED. Allocations/queue_reason are not
  reconstructed decisions. No selectors executed or historical reasons fabricated.
- Cache hit/miss/ratio, trusted real chunk coverage, eviction cause history, synchronization
  timing and missing time/attempt instrumentation explicitly unavailable. Future fields
  documented without modifying main instrumentation. No cache/NFS/FS-Cache double count.
- Each GET re-reads atomic publication, sees new captures without restart/source writes.
  Stale source private rows withheld; worker age separate from source/job age. Demo
  ignores even malformed application config; hybrid actual namespace never demo fallback.
- No new UI/collector/report integration/dependencies; frontend compatibility with phase9
  capabilities tested. Older replay APIs/protocols and simulated reports unchanged.

## Files created/modified

All paths relative to monitoring-lab. **12created,19modified, none removed.**
Ignored runtime logs/audits/fixtures under var are not source-file changes.

Created:

- backend/monitoring/application/__init__.py
- backend/monitoring/application/config.py
- backend/monitoring/application/sources.py
- backend/monitoring/application/values.py
- backend/monitoring/application/cache.py
- backend/monitoring/application/jobs.py
- backend/monitoring/application/artifacts.py
- backend/monitoring/application_api.py
- config/application-sources.example.json
- tests/test_application_data.py
- docs/LIVE_APPLICATION_DATA.md
- docs/handovers/phase-09.md

Modified:

- .env.example
- .gitignore (local owner-grant profile excluded)
- AGENTS.md
- README.md
- backend/monitoring/config.py
- backend/monitoring/__init__.py
- backend/monitoring/api.py
- frontend/src/api.ts
- frontend/src/App.test.tsx
- tests/test_foundation.py
- tests/test_documentation.py
- docs/PROJECT_CONTEXT.md
- docs/ARCHITECTURE.md
- docs/API_CONTRACT.md
- docs/METRICS_CATALOG.md
- docs/DECISIONS.md
- docs/ROADMAP.md
- docs/STATUS.md
- docs/HANDOFF.md (106lines)

## API changes

GET-only /api/monitoring/v1/live/application/session,sources,datasets,datasets/{id},
jobs,jobs/{id},jobs/{id}/{training|checkpoints|recovery|scheduler}. No original API changed.
Separate owner bearer auth503disabled/401missing-expired,404cross-owner,400bad query,
405writes,503source unavailable. Common envelope preserved; origin actual,
observation operator_snapshot, authorization_scope exact_owner. Data statuses include
AVAILABLE,STALE,PARTIAL_RECORD,NOT_INSTRUMENTED, metric INVALID_RECORD; null never guessed0.
Capabilities phase9/application_adapters/application_sources_configured added; last is
configuration boolean, not readiness. Full fields/bounds in API_CONTRACT Phase9 appendix.

## Database changes

**None.** Monitoring schema stays3 with original migration checksums untouched.
Original schemas/data not opened, altered, migrated, initialized, backed up or copied.
ReadDatabase SELECT authorizer denies writes/attach/PRAGMA/functions outside allowlist;
only in-memory disposable copies deserialize from approved monitoring-owned sealed bytes.
No persistent application metrics table or poller added.

## Tested commands and outcomes

Run from monitoring-lab with local runtime PATH/PNPM_BIN below:

```bash
export PATH="/home/rana/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin:$PATH"
export PNPM_BIN=/home/rana/.cache/codex-runtimes/codex-primary-runtime/dependencies/bin/fallback/pnpm
"$PNPM_BIN" --dir frontend build
"$PNPM_BIN" --dir frontend test
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m unittest discover -s tests -v
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m unittest discover -s tests -p test_application_data.py -v
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m unittest discover -s tests -p test_documentation.py -v
git diff --check
```

- Baseline170Python/113frontend PASS; Git initially clean.
- Build/typecheck PASS77modules; frontend114PASS (one added phase9 compatibility case).
- Full211Python PASS in14.544s. This includes existing default8091 start/build/stop/restart,
  configured port, occupied-listener safety, routing/API/database and Phase8 regression.
- Final41application PASS in2.045s after final conservative dataset identity/type/duplicate
  proof check and improved zero-byte-presence assertion. Full211 preceded that refinement;
  rerun relevant41application and3documentation tests, no broader repeated test needed.
- Required cases covered:registry/DB unavailable; partial/missing ownership/optional fields;
  status filters/query injection/duplicate arguments; owner-list/child/cross-owner artifact
  isolation; updates detected; source stale/mtime not freshness; disconnected worker
  unknown coverage without job mutation; demo/live/hybrid/auth separation; expired grant/
  token reuse refusal; whole-file alias/zero-size/proof/reset/revoked/missing schema;
  checkpoint/recovery projection; absent scheduler/sync/hit/chunk/eviction instrumentation;
  bounded strict JSON/summary/timing/epoch ambiguity; per-rank rate; no raw logs/secrets;
  source bytes+directory unchanged; authorizer write/attach/PRAGMA/extension deny;
  path escape/symlink/hardlink/hash/WAL/view rejection.
- New actual-loopback startup test launches own start_monitoring.sh in live AND hybrid
  with monitoring-owned source-format fixtures. Authenticated GET returns only owner
  records; unauthenticated401; SPA200; process terminated by test. No Pi calls.
- Initial34new suite had1ERROR (test reused mode-bound DB across live/demo); fix fixture
  separate DB,34then40then41PASS. No failing application behavior remains.
- Documentation/link/JSON/handoff limit3PASS; diff whitespace PASS. HANDOFF106lines.
- Original482hashes unchanged;12new+19modified monitoring files only, no removal. Audit
  var/phase9-isolation-audit.json; manifest var/phase9-changed-files.txt. No instance left.
- Logs:var/phase9-baseline-python.log,phase9-baseline-frontend.log,phase9-python.log,
  phase9-application-tests.log,phase9-frontend.log,phase9-build.log.
- No Phase9 browser session: no layout/UI change; automated frontend compatibility and
  earlier interactions covered. Phase8 desktop/mobile evidence remains historical.
- Actual private application verification NOT RUN. No provided real owner grants,
  snapshots or publication process; fixtures are not live-private verification.

## Known issues

No automated trusted publisher/auth integration/revocation feed, global app admin,
shared-reader ACL integration, application UI/report integration or live original DB
connection. Operator snapshots must be coherent/inactive; header/hash alone cannot
establish capture coherence. Profile/grant updates require only monitoring restart;
expiry enforced per request. Read/hash filesystem latency is bounded by size, not a
hard timeout; SQL progress limit covers query work, not arbitrary blocked OS reads.

Real chunk proof/hit counts/eviction history/sync timing and durable job-bound scheduler
history/reasons unavailable, not future-work placeholders returning demo data. Final
summary != time history; per-file epoch timestamps/attempt missing. Physical power and
trainer restore cannot be inferred. Source schemas/mapping remain deployed-unverified.
Phase6 UI/full engine incomplete. Phase8 pi02/pi03 and all Pi sidecar/NFS PENDING;
pi01 agent was verified in Phase8, no new hardware checks in Phase9.

## Unverified assumptions

Authorized operator can establish identity/owner and coherent backup/current controller
epoch, publish protected source images and trusted owner/job/rank artifact bindings.
Actual deployed schema versions and optional table/artifact presence may differ from
inspected checkout; readers fail closed or report missing. No active original DB is
assumed safe to open read-only/immutable. Neither source files nor fixture tests prove
private production availability, authorization or training correctness.

## Remaining tasks

None for implemented Phase9 fixture acceptance. Actual private provisioning/verification
requires an authorized operator; leave disabled otherwise. Future instrumentation fields
and semantics are documented in LIVE_APPLICATION_DATA, not added here. Phase10 and
unfinished Phase6 remain unstarted/uncompleted as recorded, not silently included.

## Exact next step

**STOP after Phase9.** Await explicit Phase10 assignment. Operator may independently
provision real authorized snapshots/grants using LIVE_APPLICATION_DATA and record
private production verification; never weaken authorization to obtain a demonstration.
Suggested manual checkpoint:feat(monitoring): add owner-scoped read-only application adapters.
No commit/push authorized or performed.

## Whether original project files changed

**None.** Original482baseline SHA256 values preserved; source manifest confined to
monitoring-lab. No original SQLite/API/helper import/migration/backup, website/auth/schema
change, Pi deploy/SSH/agent restart, NFS config/payload probe, cache/job/scheduler action,
MQTT/reboot/relay command or instrumentation added. No automatic commit/push/integration.

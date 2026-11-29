# Live application data — Phase9

Updated2026-11-21, Asia/Dhaka. Implementation uses actual-record **operator snapshots**,
not a direct connection to the running original database. Source-format fixture tests
verify readers; no authorized real private snapshot or owner mapping was supplied.
Private production verification is NOT RUN. Default endpoints remain closed.

## Authorization and startup

Default demo remains localhost127.0.0.1:8091 and ignores application profiles, files
and tokens. Live/hybrid require a separate explicit application profile. Phase8
infrastructure admin/student tokens, demo identities, original website cookies and
original session secrets never authorize application records. There is no global
application-admin bypass. Each token is an expiring grant for exactly one verified
owner; shared-reader datasets are conservatively withheld until ACL integration exists.

A trusted operator must first verify the requesting person's actual original owner
identity and authorization. Do not infer it from a submitted username, demo student,
node access, ability to read this checkout, or possession of an infrastructure token.
If that verification is unavailable, leave enabled=false; no private records are exposed.
Provision tokens privately and individually, with a short explicit timezone expiry.
Never reuse another owner, sidecar, infrastructure or website token. The application
validates configured tokens are distinct from its configured infrastructure tokens;
operators must also prevent reuse across external systems. Grants are read on startup;
expiry is enforced on every request. Restart only the independent monitoring service
to revoke/change a grant immediately; never restart original services.

1. Copy [disabled profile](../config/application-sources.example.json) to
   config/application-sources.local.json inside monitoring-lab (ignored by Git).
2. Set owner to the **verified exact** jobs/storage owner, choose a near-term expires_at,
   set enabled=true only after authorization and coherent snapshots are provisioned.
3. Keep profile/snapshot directories private to the monitoring operator (0700/0600).
   Use a unique random32–256ASCII token in the named environment variable; don't put
   it in URLs, commits, screenshots or shell command arguments. A local foreground
   shell can use `read -r -s MONITORING_APPLICATION_OWNER_TOKEN`, followed by
   `export MONITORING_APPLICATION_OWNER_TOKEN`; this does not echo the secret.
4. From monitoring-lab, after building frontend assets:

```bash
MONITORING_MODE=live \
MONITORING_APPLICATION_SOURCES=config/application-sources.local.json \
./start_monitoring.sh
```

Use mode=hybrid to retain separate simulated pages. Phase8 node config is independent
and optional; application reads do not poll Pis or require the main website. Port8091
and localhost defaults remain. Stop your own foreground process with Ctrl+C; do not
stop a preexisting user's instance. No new application UI is added in this adapter phase;
use the GET APIs below with Authorization: Bearer <private owner token> in a trusted
API client. Existing demo cache/jobs/report pages remain simulated; /live remains
node/NFS-only. Never relabel those pages/reports as real application measurements.

## Coherent snapshot publication

Source root must be a subdirectory of monitoring-lab/var, separate from the monitoring
DB. Only the fixed configured publication filename is read. No request selects an
owner, source path, URL, database, SQL statement, or artifact path.

Obtain a **consistent standalone rollback-mode SQLite image** through an already
trusted operator-controlled backup/export process. This project supplies no command
that opens an active original DB, calls its backup/checkpoint/migration helpers, copies
its main file, or changes its journal mode. Never copy the main file alone from WAL
mode, set immutable on a changing database, or publish a source needing WAL/SHM/journal
replay. Published images must be sealed/inactive, contain all committed snapshot pages,
use SQLite read/write header versions1/1 and have no outstanding journal. A header/hash
cannot prove capture coherence; that guarantee belongs to the authorized publisher.

Original get_connection sets WAL; initialize_db and other helpers can migrate/write.
No original Python modules are imported. The reader opens approved snapshot files only
with OS read-only/no-follow descriptors, hashes stable bounded bytes, then deserializes
into **in-memory** SQLite with query_only, trusted_schema off, temp_store=MEMORY,
extensions disabled and a SELECT/table/function authorizer. It never asks SQLite to
open a source filesystem path or touch its sidecars. Unknown views/virtual tables fail
closed. Partial ordinary schemas are accepted only where ownership can still be proved.
See [SQLite URI immutable semantics](https://www.sqlite.org/uri.html) and
[SQLite read-only WAL requirements](https://www.sqlite.org/wal.html#read_only_databases).

Example publication shape (hashes are illustrative, **not** actual result evidence):

```json
{
  "schema_version": 1,
  "generation": "capture-001",
  "published_at": 1795200000,
  "sources": {
    "jobs": {
      "path": "capture-001/jobs.sqlite3",
      "sha256": "0000000000000000000000000000000000000000000000000000000000000000",
      "captured_at": 1795200000,
      "format": "sqlite-rollback-image"
    },
    "registry": {
      "path": "capture-001/registry.sqlite3",
      "sha256": "0000000000000000000000000000000000000000000000000000000000000000",
      "captured_at": 1795200000,
      "format": "sqlite-rollback-image",
      "controller_epoch": "publisher-verified-current-controller-epoch"
    }
  },
  "artifacts": []
}
```

Publish immutable generation files first, then atomically replace publication.json
from within its directory. Retain old generation files while concurrent readers finish.
Hashes are lowercase SHA256 of complete bytes; captured_at/published_at are UTC Unix
seconds. Do not update captured_at merely to keep old captures looking fresh. Record
when bytes were coherently captured; it is not the job updated_at or trainer sample time.
No watcher/background publisher is installed. Every authorized GET re-reads publication;
new generations are visible on the next request, hash mismatch/interrupted publication
fails closed. Concurrent changes cannot become partially joined observations.

Registry snapshot must include the storage_* immutable dataset tables and optional
cache_registry_* tables from the **same** registry capture. If only jobs are available,
omit registry; its status is unavailable. Do not combine different controller epochs.
The descriptor's controller_epoch must be established by the authorized publisher as
current; it cannot be recovered reliably from historical session rows. Omission means
unknown cache coverage, even if a historical row says ACTIVE. No epoch/heartbeat is
refreshed by monitoring. Inventory trust is advisory recorded evidence, never placement
eligibility or proof that a worker can serve data now.

Bounds: profile16KiB, publication1MiB, each DB32MiB, artifact1MiB, source relative path512
characters; regular files only, no symlinks/hardlinks. Max50owned datasets,10,000manifest
entries/inventory rows,200jobs/child rows (+truncated flag),16artifacts/job,1000epoch points,
1000catalog artifacts. SQLite progress deadline1s plus bounded32MiB read/hash/schema work;
this is not a hard end-to-end filesystem latency guarantee. Freshness default30s,
configurable5–300s. Cache sessions additionally require original15s heartbeat and session
fresh_until/current identity/epoch/full-inventory conditions. Offline worker coverage is
null, never measured zero or a job failure. Job status is recorded DB status, independent
of current worker reachability. No stale private rows returned; source metadata remains.

## Published training artifacts

Explicitly add descriptors to artifacts; the API never follows jobs.storage_path,
checkpoint_path, user-provided paths or nested JSON filenames. Descriptor:
owner,job_id,kind,profile,path,sha256,captured_at,optional rank. Owner and job binding must
be attested by the publisher; corresponding job ownership is checked **before** artifact
access. JSON job_id must match, DDP rank must match both descriptor and recorded job
ranks. No raw arbitrary logs, predictions, user job_config, lease/attempt tokens,
node IPs, payloads, checkpoint pickle or details_json are exposed.

| kind | profile | Supported source | Exposed evidence |
|---|---|---|---|
| example-summary | classification-v1 | examples/classification_project/train.py summary.json | Final loss/steps, accuracy fraction→percent, optional recorded timing |
| example-summary | ddp-classification-v1 | examples/ddp_project/train.py per-rank summary.json | Same, recorded world_size/rank, derived per-rank final-loop samples/s where counts/duration exist |
| example-summary | scheduling-v1 | examples/scheduling_project/train.py summary.json | Final loss/steps; unsupported metrics absent |
| example-summary | checkpoint-example-v1 | examples/checkpoint_project/train.py summary.json | Final MSE as squared error (not final_loss), steps/timing; missing explicit |
| system-timing | job-timing-v1 | Already-written results/system-timing.json | Whitelisted schema1 seconds, never call build_report/write_report |
| reference-epoch-log | tiny-cnn-epoch-v1 | training/reference/tiny_cnn_train.py exact Worker/Epoch/Loss/Acc format | Separate per-file rank epoch series; no timestamp/global-step/attempt inference |

Summaries are final reports, never histories. Artifact attempt is null because inspected
formats do not attest attempt identity. DDP per-rank rate is samples_processed_per_rank /
final-attempt loop seconds; it includes reported checkpoint/delay/synchronization time,
not pure compute or full-group throughput. Never sum ranks or join files/attempts.
Epoch resets, mixed ranks or inconsistent epoch totals reject that log. Raw nonmetric
text is discarded. Checkpoint journal phase=COMMITTED records publication commit only,
not trainer restore. Recovery returns recorded header labels/time/node only; copy does
not establish resume, and heartbeat does not establish electrical power.

## Unavailable instrumentation and future work (not implemented in main project)

- Cache hits/misses/ratio: need timestamped lookup events with explicit layer, dataset/
  artifact/job owner, outcome definition and denominator. Byte inventory is not a hit count.
- Chunk coverage: need trusted immutable per-file chunk range/digest manifests and
  authenticated verified chunk evidence bound to current worker/session/epoch. Current
  VERIFIED entry is whole-file only; claimed partial bytes never count as chunk proof.
- Eviction cause/history: need object digest/bytes/time/cause in durable events.
  CACHE_REMOVED alone records membership change, not eviction identity or reason.
- Training time series: need structured timestamped job/attempt/rank/step/epoch records,
  clocks/units and aligned processed sample counters. Existing final summaries lack history.
- Synchronization latency: need defined per-rank collective/barrier spans and aligned
  clock/operation scope. parameters_synchronized boolean is not elapsed time.
- Scheduler history/reasons: need durable owner/job/attempt-bound timestamped decisions,
  candidate constraints/cache snapshot/policy/recorded reasons with privacy/retention.
  Existing opt-in in-memory global diagnostics have no durable job/time binding.
- Confirmed recovery: need explicit trainer checkpoint selection/restore/resume events
  with attempt/rank identity; controller checkpoint publication alone is insufficient.
- Production authorization: future trusted identity/owner/ACL integration with short-lived
  scoped grants and revocation/audit. Original website auth/accounts/sessions unchanged.

None of that instrumentation, automatic publication, original integration, private
cross-user reporting, Pi deployment or real recovery/control is implemented here.


## Phase10 follow-up — 2026-11-29

Private source authorization/publication semantics unchanged. Default remains closed;
no real owner grant/snapshot supplied. Host/CSRF/token hardening does not create original
SSO or private app UI. Snapshot APIs never compressed by synthetic-history optimization.
Monitoring-only backup helper does not export original DBs or published source images.
Read INTEGRATION_GUIDE/DEPLOYMENT/LIMITATIONS for future integration and history boundaries.


Resumed Phase6 completion2026-11-29 adds only demo operations UI/local notifications.
Owner-scoped actual snapshot APIs are unchanged; simulation never authorizes real recovery,
power or global private events. No original instrumentation added.

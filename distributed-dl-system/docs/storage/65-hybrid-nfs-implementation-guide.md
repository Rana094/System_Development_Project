# Hybrid NFS system implementation and supervisor guide

This guide explains how the distributed ML system accepts student jobs, publishes
immutable inputs, schedules work on eligible Pis, stages files, and recovers
from worker failure. It follows the design and implementation in this repository
and distinguishes the deployed pilot from local experiments and future work.

**Deployed scope:** v8 release `pilot-20261111-074d980811f0` was accepted on the
controller, pi02 and pi03 over private Ethernet. pi01 was deferred. The pilot
uses CPU-only offline worker environments. The controller and its storage remain
a single point of failure. [Live acceptance report](64-v8-pilot-deployment.md)

**Jump to:** [Architecture and technologies](#1-what-hybrid-means) ·
[Build steps](#2-build-the-system-step-by-step) ·
[Tests and results](#3-test-measure-and-report) ·
[Deployment guide](#4-operate-or-reproduce-the-deployment) ·
[Supervisor walkthrough](#5-present-it-to-the-supervisor)

## 1. What “hybrid” means

| Layer | Technology | Responsibility |
|---|---|---|
| Student and operator interface | Existing Flask portal, served by Waitress in the pilot | Authenticated uploads, job controls, progress, results and admin storage observations. |
| Shared input bytes | Linux NFSv4.1 over TCP on the private LAN | Read-only access for trusted worker agents to the controller’s immutable input objects. |
| Controller application | Python and local SQLite | Input ownership, manifests, queue, reservations, attempt leases, worker cache inventory and checkpoint heads. |
| Worker application | Python, local disk and local SQLite | Verified persistent object cache, per-attempt pins, copy admission and private workspaces. |
| Identity and integrity | SHA-256, request-bound HMAC, worker credentials and leases | SHA-256 identifies content. HMAC authenticates messages. A lease fences execution and publication. |
| File publication | Linux file descriptors, bounded streaming, `fsync` and atomic no-replace rename | Publish complete immutable files and preserve a concurrent writer’s object. |
| Process and network isolation | systemd, Linux namespaces via Bubblewrap, dedicated UID/GID, nftables and a watchdog | Give training its own inputs and outputs. Restrict access to host state, credentials and network peers. |
| Distributed training | Existing PyTorch DDP with CPU Gloo | One logical rank per reserved worker, coordinated launch and a consistent checkpoint across ranks. |
| Recovery and output | Authenticated checkpoint transfer and a protected result bridge using the existing SSH/rsync channel | Commit validated checkpoints on the controller, restore through trusted agents and collect fenced results. |

Linux supplies the NFS client, server and filesystem primitives. The work here
is in Python application logic and Linux system configuration. The deployment
uses the stock kernel. The research contribution is the integration of verified
input locality with resource-aware scheduling and fault-tolerant ML execution.

### Data flow and trust boundaries

```mermaid
flowchart TD
    Student["Student browser"]
    subgraph Controller["Controller laptop · trusted services"]
        Portal["Flask portal · authenticate and validate upload"]
        Snapshot["Private job snapshot"]
        CAS["Immutable SHA-256 input objects"]
        DB[("Local SQLite · jobs, manifests, leases and cache registry")]
        Scheduler["Fair queue · eligible resources first · locality on ties"]
        Collect["Trusted checkpoint validation and result collection"]
        Saved["Local committed checkpoints and results"]
        Retry["Fence failed attempt · select committed checkpoint"]
        Portal --> Snapshot
        Snapshot --> CAS
        Snapshot --> DB
        DB --> Scheduler
        Collect --> Saved
        Saved -->|Logs and results| Portal
        Saved -->|Recoverable head| Retry
        Retry -.->|Fresh attempt| Scheduler
    end
    subgraph Worker["pi02 or pi03 · each with its own cache"]
        Agent["Trusted agent"]
        Local[("Persistent local object cache")]
        Check{"Required hash and size valid locally?"}
        Fetch["Fetch missing or corrupt object · verify · publish"]
        Workspace["Private attempt workspace and pins"]
        Barrier["Valid lease · all required inputs and ranks ready"]
        subgraph Sandbox["Isolated student process"]
            Train["PyTorch training"]
            Output["Private checkpoint candidates and results"]
            Train --> Output
        end
        Agent --> Check
        Local --> Check
        Check -->|Hit| Workspace
        Check -->|Miss or corruption| Fetch
        Fetch --> Local
        Fetch --> Workspace
        Workspace --> Barrier --> Train
    end
    Student -->|HTTP upload| Portal
    CAS -->|Read-only NFSv4.1 input bytes| Fetch
    Scheduler -.->|Reserve and send authorized plan and lease| Agent
    Agent -.->|Signed inventory reports| DB
    Output -->|Trusted transfer| Collect
    Train -.->|Controller detects failure| Retry
    Saved -->|Trusted restore on a retry| Workspace
```

Solid arrows show file movement or processing. Dashed arrows show control and
metadata. The **cache registry** is the SQLite view of what the trusted agents
last reported. The **cache** is the actual data on a Pi. Neither a digest nor
an inventory entry grants a student access to an object. HMAC authenticates
messages. Confidentiality depends on the reviewed network and transport.

### Where the data lives

| Location | Contents and authority |
|---|---|
| Controller `/srv/ml-shared/objects` | Authoritative input objects. The trusted local publisher creates files. The NFS export exposes only this tree to the selected hosts. |
| Controller pilot state, `/var/lib/dl-hybrid-pilot/<release>/controller/` | Local SQLite, private job snapshots, authentication state, scratch and committed checkpoints. |
| Worker `/srv/mlnfs/inputs` | Guarded read-only view of the controller export. The trusted stager uses it when a required object is missing locally. |
| Worker pilot state, `/var/lib/dl-hybrid-pilot/<release>/` | Protected local cache, worker state, workspaces and checkpoint spool. Each Pi has independent copies. |
| Training process view | Projected inputs for one attempt, approved offline environment, and private writable output locations. The agent holds the NFS mount, cache and credentials outside that view. |

## 2. Build the system step by step

The sequence below is also a reproduction plan for a new implementation. Start
with local fixtures and a disposable job database. Move to a private test
cluster after the stage-specific checks pass. Use the reviewed operations in
section 4 for any installed host.

### Step 0. Map the existing system and preserve its behavior

1. Record the Git state, Python environments, worker IDs and actual interfaces.
   Find the real upload, job state, dispatcher, agent, checkpoint and DDP entry
   points. Run the safe local baseline and record pre-existing failures.
2. Draw the trust boundaries. Separate student payloads from privileged
   publication, agent credentials and controller state. Identify which code is
   allowed to grant execution, accept a result and advance a checkpoint head.
3. Preserve existing job IDs, states, queue fairness, reservations, leases and
   formats. Add schema through versioned, idempotent migrations. Rehearse with
   a consistent local SQLite backup and a separate restore target.

The project’s ordinary defaults are **legacy storage, cache off, staging off
and resource scheduling**. The protected v8 profile explicitly enables NFS,
cache and storage-aware staging with locality policy. Backend choice is pinned
per job, and existing unbound jobs retain their legacy interpretation. An NFS
flag alone does not provision an isolated runtime. [Audit](00-audit.md) ·
[Manifest and lifecycle design](02-manifests-and-lifecycle.md) ·
[Configuration](03-configuration.md) · [Per-job storage selection](13-storage-selection.md)

### Step 1. Set up a restricted NFS input path

1. On the controller, establish a dedicated local input tree and an unexported,
   publisher-owned scratch directory on the same filesystem as the object tree.
   Keep SQLite, uploads, checkpoints, results and secrets outside the export.
2. Review an explicit client allowlist. The pilot uses controller
   `192.168.10.214`, pi02 `192.168.10.150` and pi03 `192.168.10.101`.
   The deployed export uses `ro,sync,root_squash,subtree_check,secure,sec=sys`.
   The two clients mount NFSv4.1 over TCP with `ro,nosuid,nodev,noexec,hard`.
3. Provide an on-demand mount and verify the exact source, version, options and
   mounted identity before worker access. An ordinary directory left under a
   failed or absent mount cannot pass admission. Mount command timeouts and
   per-job I/O supervision address different failure modes. A hard NFS read can
   remain blocked after the application times out.
4. Use a trusted agent identity and isolate the trainer. `root_squash` maps
   client root away from server root. `AUTH_SYS` and the host allowlist establish
   a host boundary. The application and sandbox enforce student-level access.
5. Verify a known public test artifact on each selected Pi and test read-only
   denial. The recorded test checks the hash and gets `EROFS` from an attempted
   write-open without writing or truncating bytes.

The typed storage adapters separate local publication from NFS reads. They
validate canonical relative keys, refuse unsafe links and file types, and
propagate permission or network failures. The NFS adapter checks the opened
descriptor’s mount identity. [NFS infrastructure and rollback](10-phase2-completion.md) ·
[Controller input adapters](11-controller-input-adapters.md) ·
[Mount and I/O health](12-input-health.md) ·
[NFS client setup](06-nfs-client-setup.md)

### Step 2. Receive the upload and create an immutable input binding

1. The student submits a project ZIP and optional dataset to `POST /api/jobs`
   or selects a bundled example. Flask checks the owner session and CSRF token.
   It validates job fields and uses bounded archive extraction with traversal
   and unsafe-link rejection. Uploaded paths are resolved inside a controlled
   temporary upload directory.
2. Insert a `RECEIVED` job and its backend intent in SQLite. Under the existing
   job snapshot lock, copy the code and data into a temporary local job
   directory. Inventory and hash the files, flush and verify the snapshot, then
   atomically rename it into place and mark the job `STAGED`. This is the
   **controller snapshot**. The worker’s later input preparation is a separate
   stage.
3. Background preparation reads the owner-authorized snapshot. For each file,
   stream into a unique private scratch file in bounded chunks. Check the copied
   bytes against the expected size and SHA-256, make the file read-only
   (`0444`), call `fsync`, and publish with
   `renameat2(RENAME_NOREPLACE)` on the same filesystem. Flush directory
   metadata after publication. The final relative key is
   `sha256/<first-two-hex-characters>/<full-digest>`.
4. If an object with that digest already exists, verify the existing bytes and
   reuse the object. Concurrent publishers cannot overwrite each other.
   A mismatching existing object fails validation. A crash before publication
   leaves a private partial file. A crash after publication but before the DB
   binding can leave a complete unreferenced object that a retry can verify and
   reuse. Publication and binding are separate operations with recovery checks.
5. Persist exact source, requirements and dataset version identities. A manifest
   maps canonical relative paths to type, SHA-256 and byte count, with directory
   and executable information where relevant. Dataset versions are immutable.
   New bytes get a new digest and a new version when the dataset is updated.
   Physical deduplication is independent of the owner and reader ACLs. A
   student knowing a digest cannot claim another owner’s dataset.
6. Have compatible worker agents prepare approved offline environment metadata
   and return authenticated receipts. Only then enqueue the prepared job.
   Existing managed jobs can be explicitly registered through the protected
   snapshot verifier. Keep their old data and bindings loadable.

This flow deliberately retains the private controller snapshot and publishes
content-addressed objects separately. It trades some controller disk space for
compatibility and clear ownership. [Portal upload](../../controller/student_portal.py) ·
[Snapshot writer](../../controller/job_storage.py) ·
[Artifact registrar](../../hybrid_storage/artifacts.py) ·
[Registry and job binding](17-registry-and-job-inputs.md) ·
[Legacy registration](18-legacy-registration-and-phase4.md) ·
[Versioned manifest schemas](schemas/dataset-manifest-v1.schema.json)

### Step 3. Build a verified persistent cache on each worker

1. Provision a private **local** cache directory and local SQLite database on
   each worker. Store verified objects by the same SHA-256 key. Store size,
   state, last verification, last use and file fingerprint in `cache_objects`.
   `cache_pins` records the exact job and attempt using an object.
2. On a required object, use a verified local read. Recheck size and SHA-256 at
   staging. Reject a missing, altered or unsafe local object, even if the
   filename looks correct. Trust the complete verified bytes only.
3. For a miss, check quota and free-space reserve, take a bounded fetch slot
   and coordinate competing copies of the same digest. Stream from read-only
   NFS into a unique local `.part`. Verify size and hash, flush and publish
   atomically. Retry only allowed transient failures within the bound.
   An expired helper can retain a capacity slot until reaped, but it cannot
   publish a late object.
4. Protect the interval from fetch through workspace pin creation. Project the
   authorized logical files into a private per-attempt workspace. The deployed
   path uses independent local copies and read-only input projection. Outputs
   and checkpoints use separate locations. Unpin after exact-attempt
   termination or confirmed quiescence, including cancellation and lease
   expiry. Reconcile durable state after an agent restart.

**Transfer accounting example:** In the staging event shared from a student
job, pi02 reused 6 B and fetched 234,803 B. The subsequent 234,809 B workspace
copy was local. With the same bytes and valid cached objects on that Pi, the
same job inputs can stage 0 B from NFS. Bytes copied to the workspace and bytes
transferred over NFS are separate measurements. [Worker cache](19-worker-cache.md) ·
[Fetch protocol](20-cache-fetch.md) · [Workspace lifecycle](21-private-workspaces.md)

### Step 4. Build the central cache registry

The controller needs an inventory of **which hashes** are present on each Pi.
An aggregate cache size cannot answer whether those bytes belong to a job.
Keep registry metadata in the controller’s local SQLite database.

| Record | Key fields and purpose |
|---|---|
| Artifact authority | SHA-256, exact size and object key. The job manifest determines which registered artifacts the job may stage. |
| Worker | Stable worker ID, enrolled authentication principal, enabled/revoked state and last seen time. |
| Cache identity | Persistent cache ID and epoch high-water mark. A restarted reporter advances its epoch so old inventory cannot revive. |
| Inventory session | Worker, cache epoch, controller epoch, session ID, last sequence, full-report status, heartbeat/inventory timestamps and disk capacity. |
| Entry | One `(session_id, sha256)` row. Store size, verified bytes, state, verification time and observation sequence. |
| Event | Unique session and sequence with kind, previous sequence when applicable, body digest and receive time. |

1. Enroll each worker with its own protected HMAC key. The controller sends a
   signed challenge to `POST /resources/cache-inventory` with worker identity,
   session, controller epoch, nonce and last accepted sequence.
2. The agent verifies the challenge, verifies its registered cache records, and
   signs the response against that exact challenge. On startup or reconnect the
   response is `FULL`. Later messages carry `CACHE_ADDED`, `CACHE_REMOVED` or
   a liveness `HEARTBEAT`. Periodic full scans force byte hashing and reconcile
   missed changes. The documented defaults are 30 s full reconciliation, 15 s
   heartbeat freshness and 90 s inventory TTL.
3. The controller validates the MAC, pending challenge, credential, epochs,
   cursor and registered hash/size pairs. Apply rows and the cursor in one
   transaction. An exact duplicate leaves the state unchanged. A stale
   sequence, revoked key, conflicting reply or wrong session is rejected.
4. For placement, require a fresh active session with a full snapshot and a
   live heartbeat. An unchanged heartbeat updates liveness and disk data
   without refreshing old object evidence. On an offline or invalid report,
   exclude the inventory from locality calculations. Stage-time verification
   still decides whether actual bytes can be reused.

[SQLite registry schema](../../hybrid_storage/cache_registry_schema.py) ·
[Authenticated inventory protocol](23-authenticated-cache-inventory.md) ·
[Coverage API](24-cache-coverage.md)

### Step 5. Integrate locality into the existing scheduler

1. Apply owner quotas, queue fairness, resource feasibility, worker availability,
   environment compatibility, reservations and leases as before. For DDP,
   consider complete compatible groups at the required world size.
2. Deduplicate the authorized required file set by digest. For each eligible
   worker, match required hashes and sizes against its fresh verified session.
   Count each digest once **per worker**, even when multiple manifest paths
   use it. For a group, sum the per-rank missing bytes across workers.

```python
required = {entry.sha256: entry.size_bytes for entry in authorized_inputs}
verified = fresh_verified_inventory(worker_id)  # hash -> exact byte count
missing = {sha: size for sha, size in required.items()
           if verified.get(sha) != size}
missing_bytes = sum(missing.values())
cache_hit_bytes = sum(required.values()) - missing_bytes
```

3. In the deployed `locality` policy, lower missing bytes is a deterministic
   secondary factor among resource-equivalent candidates. For single workers,
   locality compares candidates tied on the original CPU and available RAM
   ordering. Missing or stale inventory triggers the resource baseline instead
   of inventing a cold-cache estimate. Log the requested and effective policy,
   eligible/filtered nodes, inventory freshness, missing bytes and reason.
4. Reserve the chosen worker or group and send the full authorized manifest,
   attempt identity and lease. The agent re-verifies local objects rather than
   treating the scheduler’s estimate as a list of files already present.

The local correctness fixture uses **502 MB** of required bytes. It measures
0 MB missing on pi01, 2 MB on pi02 and 502 MB on pi03. These are fixture
identities. The deployed pilot’s warm jobs logged 0 missing bytes on both
workers, with resource ordering deciding those placements because there was
no resource tie. [Fixture](25-cache-registry-acceptance.md) ·
[Locality tie-breaker](39-locality-tie-breaker.md) · [Policy and choice logs](41-scheduler-policy.md)

### Step 6. Gate training on verified staging and leases

1. Preserve the existing job finite-state machine. Track attempt/rank staging
   separately from the durable job status. The portal can show `STAGING`
   while a reserved job is in `SCHEDULED`.
2. Reserve resources, issue an attempt lease, send authenticated staging plans,
   and accept READY receipts only for the exact worker, attempt, manifest and
   rank. A READY receipt acknowledges a verified private workspace.
3. Before launch, recheck the current reservation, lease and receipt. Pass the
   private local input path to the existing launcher. Cancellation, an expired
   lease or failed preparation withholds launch. Never silently switch to a
   direct-NFS training path or writable shared folder.
4. On lost contact or restart, reconcile durable staging and ownership records
   before releasing a reservation or retrying. Reject late READY, completion
   and result messages from old attempts. Release pins only after the old
   process tree is known stopped or appropriately fenced.

[Staging state and start gate](26-staging-lifecycle.md) ·
[Dispatch integration](27-staging-dispatch.md) · [Cleanup and recovery](28-staging-recovery.md)

### Step 7. Commit checkpoints and resume safely

1. The supported training workload writes a candidate using the existing SDK.
   Resume state depends on the workload and can include model, optimizer, RNG,
   scheduler and the next unprocessed batch or step. Final model/results files
   and recoverable checkpoint state serve different purposes.
2. The trusted collector checks the live attempt and lease, then streams the
   candidate into a private controller location. Verify the declared size,
   digest, allowed members and checkpoint metadata. Preserve the existing
   checkpoint format and keep tensor payloads opaque to publication checks.
3. After verification, flush and publish an immutable candidate. In a local DB
   transaction, recheck the attempt fences and expected head, mark the record
   `COMMITTED`, and advance the authoritative head. A temporary, incomplete,
   corrupt or stale upload cannot become the resume target. A file present on
   disk alone has no committed recovery authority.
4. Detect failure and stop or fence the old attempt. Select the latest valid
   committed checkpoint for the original input/environment binding. Reserve
   a compatible replacement, restage any missing inputs, and transfer the
   checkpoint through the authenticated restore service. The new agent checks
   identity, hash, size and lease before exposing it to the trainer.
5. Confirm actual restoration from the trainer’s acknowledgement. A downloaded
   file or successful start response is insufficient. On success, collect
   results with the current lease and retain the committed checkpoint history.

[Checkpoint publication](31-checkpoint-publication.md) ·
[Single-worker recovery](32-checkpoint-recovery.md) ·
[Fault cases](33-checkpoint-fault-acceptance.md)

### Step 8. Apply the same rules to a DDP group

1. The existing launcher assigns one logical rank per worker, supplies rank,
   world size and rendezvous settings, and uses PyTorch Gloo on the CPU pilot.
   The bundled workload uses `DistributedSampler`. Each worker still stages
   the **whole required dataset** because samples can change by epoch. Use
   narrower per-rank artifact sets only when the workload defines real shards.
2. Reserve the whole group, stage in parallel with bounded reads, and wait for
   every READY receipt and valid lease before launch. On a partial failure,
   abort or fence the group and reconcile all rank reservations.
3. At a consistent save point, all ranks contribute state and acknowledge the
   save. Rank 0 writes **one existing v2 archive** with metadata and
   `rank-N.pt` members. The publisher verifies expected ranks, member hashes,
   acknowledgements and every current lease, then commits one group head.
4. Recover the whole group at the saved world size with fresh leases. Validate
   input identity, rank mapping and saved progress, and wait for all ranks’
   restore acknowledgement. Two available workers are needed to resume a
   two-rank job. In the live test, the stopped agent returned before the group
   could run again.

[DDP launcher and format audit](34-ddp-audit.md) ·
[Group staging](35-ddp-staging.md) · [Group checkpoint commits](36-ddp-checkpoint-publication.md) ·
[DDP acceptance](37-ddp-acceptance.md)

### Step 9. Add optional efficiency controls

1. Record successful NFS-to-cache copy samples using payload bytes and elapsed
   transfer time. Keep a bounded rolling summary with effective MiB/s,
   variability, count and age. Warm hits, failed transfers and empty copies
   provide no successful transfer-rate sample.
2. Offer an optional `bandwidth` policy that estimates **staging seconds** from
   missing bytes, recent effective throughput and measured per-object
   overhead. Capacity, sample freshness and parallel-read assumptions affect
   the estimate. If facts are unusable, use the resource baseline. The
   estimate describes staging, and the deployed v8 pilot uses `locality`.
3. Count complete objects, parts and quarantine toward the cache quota and
   enforce the free-space reserve. For maintenance, preview an LRU plan based
   on last use. Apply only an explicitly reviewed idle plan, after checking
   ownership, unchanged object identity, mount, activity and pins again.
   The current conservative maintenance path refuses eviction while any
   pins are active. Automatic eviction is outside the deployed workflow.
4. Reconcile missing local objects after a crash and request a fresh signed
   full report following eviction. Authoritative NFS bytes, checkpoints,
   outputs and arbitrary files are outside the maintenance root.

[Transfer samples](42-transfer-observations.md) ·
[Bandwidth policy](43-bandwidth-policy.md) · [LRU and pin safety](44-cache-eviction.md) ·
[Two-Pi efficiency validation](48-phase11-live-acceptance.md)

### Step 10. Expose progress in the existing portal

| Audience | What to inspect | How to interpret it |
|---|---|---|
| Student | **Input preparation**, **Recovery progress**, **Attempts & workers**, **Distributed ranks**, logs and results on an owned job | `Cache reused` is verified local data. `Staged` is the newly fetched application payload. A restore is confirmed only after training acknowledges it. |
| Admin | **Cluster storage administration** | Worker cache usage, disk capacity, dataset coverage, inventory age, NFS mount observations and transfer history. Mount identity alone does not prove live I/O. |
| Operator or experiment runner | Structured JSON events in service journals and retained receipts | Correlate by job, attempt, worker and rank. Observe staging, copy/retry, scheduler reason, checkpoint commit and recovery confirmation. |

Use stable event names and IDs. Record sizes in bytes and measured durations
in nanoseconds. Keep manifests and checkpoint IDs sufficient for correlation
without including raw shared paths, credentials or other owners’ filenames.
Bound diagnostic retention and read work. `INPUTS STAGED` can appear in
**Recovery history** even on the first attempt, because it is a lifecycle
event. [Event dictionary and units](49-structured-events.md) ·
[Admin view](50-admin-storage-observability.md) ·
[Student recovery view](51-student-recovery-progress.md)

## 3. Test, measure and report

### Progression and failure checks

| Stage | Reproduce safely | Acceptance signal |
|---|---|---|
| Local storage and migration | Use disposable directories, source copies and an old DB fixture | Legacy/default behavior still passes. Concurrent publication deduplicates. Bad paths, links, wrong sizes and partial writes fail. |
| Worker fetch and workspace | Use fake mounts or a controlled local fixture first | Cold fetch populates cache. Warm fetch copies zero new payload. Corruption causes verified refetch. Disk-full, timeout and cancellation leave no usable partial object. |
| Inventory and scheduler | Use signed sessions and the exact 0/2/502 MB fixture | Wrong identity, replay, stale and out-of-order reports are rejected. Locality respects resource filters and falls back on unknown inventory. |
| Checkpoint and DDP | Run isolated CPU/Gloo jobs and inject failures into disposable cases | Reject partial and stale saves. Resume from a committed save. Compare restored state and output to a clean baseline, including rank synchronization. |
| Protected runtime and deployment | Rehearse the release, drain and rollback, then use an authorized maintenance window | Exact identities, isolated jobs, healthy mounts and active service units. Check cold/warm, permissions, running-job cancellation, single recovery and full-group recovery. |

Suggested safe local smoke command, from the application directory. The runner
copies source to temporary directories and excludes live databases and runtime
roots:

```bash
PYTHONDONTWRITEBYTECODE=1 .controller-venv/bin/python tools/run_tests.py --isolated \
  test_storage_config.py test_storage_backends.py test_cache_inventory.py \
  test_cache_coverage.py test_scheduler_locality.py test_queue_controls.py \
  test_sqlite_lock_safety.py
```

The [test index](../../tests/README.md) has larger suites. Use isolated sockets
for native local Gloo tests. Live SSH, service stops, network disconnects or
privileged mount tests need their own reviewed test scope and an idle cluster.
The command above passed all seven test files while preparing this guide.

### Experimental method

Use the same workload, immutable dataset version, software, resources and
hardware within a comparison. Record experiment ID, manifest/workload hash,
worker and eligibility, NFS source/options, application cache state, repeated
trial order, timestamps and raw records. Keep synthetic data generation
reproducible. Compare only the intended policy differences:

| Config | Input path | Policy |
|---|---|---|
| A | Direct input reads, no app staging | Resource |
| B | Always stage a new local copy | Resource |
| C | Stage with persistent reuse | Resource |
| D | Stage with persistent reuse | Resource plus locality |
| E, optional | Stage with persistent reuse | Resource plus measured bandwidth cost |

Direct NFS is a controlled benchmark design. Untrusted student trainers in v8
run from their private workspaces. Label cold and warm **application cache**
states and record Linux/NFS page-cache conditions separately. Keep failures
in the trial counts and report sample size and variability. Measure each stage
at its own boundary: submission, first step, staging, training, completion,
checkpoint save, restore, failure detection and restart. Use interface counters
for wire traffic or server throughput. Leave missing measures explicitly
unknown rather than filling them with zeros or proxy timings.

Phase 13 recorded 72 completed A/B/C/D component trials on one controller
host. The consolidated report contains 101 records across six experiments,
including retained failures and timeouts. It separates local workloads from
local failure rehearsals. A controlled physical-cluster A/B/C/D comparison,
NFS wire bytes, server throughput and an end-to-end speedup remain unmeasured.
[Reproduction commands, raw output and chart methodology](13-experiments.md)

### Measured live v8 acceptance

| Check | Recorded observation |
|---|---|
| Read-only NFS | Both Pis verified the known 165-byte TEST artifact over NFSv4.1. Both write-open checks returned `EROFS` (30), with zero bytes written. |
| Cold run | pi02 staged **4,024 B**, reused **0 B**, finished 12 steps and returned results. |
| Warm run | pi02 and pi03 each staged **0 B** and reused **4,024 B** on the paired warm repeat. The controller reported zero missing bytes for both warm jobs. |
| Permissions and cancellation | Anonymous and cross-owner access checks passed. A running TEST job reached `CANCELLED` and both workers returned to idle. |
| Single-worker resume | pi03 stopped after a committed step-25 checkpoint. pi02 resumed from step 25. Maximum prediction difference was 0.0 and final MSE was identical. |
| Two-rank DDP resume | pi02 stopped after the step-11 checkpoint. Both ranks resumed from step 11 with fresh leases, completed 120 steps and matched the uninterrupted model SHA-256. |
| Service startup | Both controller units and both worker units were active and enabled. The worker agents also started again during recovery. |

These are functional acceptance results from disposable TEST jobs. Live
permission tests used isolated operator-seeded sessions. Physical reboot,
controller failover, three-Pi training, and Wake-on-LAN are outside the
accepted deployment scope. See the report for exact job receipts, thresholds
and the predeployment and final local test counts. [v8 acceptance evidence](64-v8-pilot-deployment.md)

## 4. Operate or reproduce the deployment

### Configuration and code entry points

The repository’s `config/storage.json` defaults to the legacy profile. The
reviewed v8 profile uses the following storage settings as part of its
protected service configuration:

```json
{
  "storage_backend": "nfs",
  "worker_cache_enabled": true,
  "storage_aware_staging": true,
  "scheduler_policy": "locality"
}
```

| Task | Where to start |
|---|---|
| NFS export and mount review | [Server setup CLI](../../tools/nfs_server_setup.py), [client setup CLI](../../tools/nfs_client_setup.py), [server profile](../../config/nfs-server.json), [client profile](../../config/nfs-clients.json) |
| Portal, dispatcher and worker lifecycle | [Portal](../../controller/student_portal.py), [dispatcher](../../controller/dispatcher.py), [worker agent](../../agent/agent.py), [protected service entry](../../hybrid_storage/service_entry.py) |
| Hybrid runtime, launcher and isolation | [Runtime bootstrap](../../hybrid_storage/runtime_bootstrap.py), [Linux boundary](../../hybrid_storage/linux_boundary.py), [guardian](../../hybrid_storage/linux_guardian.py) |
| Worker cache and controller inventory | [Worker cache](../../hybrid_storage/worker_cache.py), [inventory reporter](../../hybrid_storage/inventory_reporter.py), [controller registry](../../hybrid_storage/cache_inventory.py), [coverage](../../hybrid_storage/cache_coverage.py) |
| Scheduler, checkpoints and recovery | [Scheduler](../../controller/scheduler.py), [locality](../../hybrid_storage/locality.py), [checkpoint publisher](../../hybrid_storage/checkpoint_publication.py), [recovery coordinator](../../controller/checkpoint_recovery.py), [trainer SDK](../../agent/dl_checkpoint.py) |
| Offline release, prepare and backup | [Pilot bundle generator](../../tools/prepare_hybrid_pilot.py), [pilot provisioner](../../hybrid_storage/pilot_provision.py), [local state backup](../../hybrid_storage/state_backup.py) |

### New lab or host rollout

1. Verify private routes and host identities, local disk and free space,
   OS/Python compatibility, native dependencies, NFSv4 support, service
   identities, isolation support and offline PyTorch/Gloo packages. Measure
   link constraints separately. The known links around 100 Mbps are a planning
   constraint. Keep data and DDP traffic on the reviewed private route.
2. On a controller/test environment, generate the NFS plans with
   `python3 -B tools/nfs_server_setup.py --dry-run` and
   `python3 -B tools/nfs_client_setup.py --dry-run`. Resolve every blocker
   and review generated configs, exact host scope, expected mount identities
   and backups. Follow the [NFS operations record](10-phase2-completion.md)
   for apply and restore. A dry-run can report blockers and does not install
   the application.
3. Generate a fresh, versioned application release from verified inventories.
   Pin source, configs and offline packages to the reviewed plan. Keep secrets
   in protected host-local files and generate worker-specific credentials.
   Rehearse migrations and backup/restore in isolated local state. The older
   [delivery toolkit](61-installation-tooling.md) prepares legacy-compatible
   source delivery. The deployed hybrid service uses the separate protected
   pilot release and its reviewed provisioner. Its current host and result
   allowlists are scoped to pi02/pi03 and must be reviewed for lab expansion.
4. Obtain operator approval for a maintenance window. Drain legacy admission,
   check jobs, reservations and leases are quiescent, and take a consistent
   SQLite snapshot. Prepare fresh protected roots and install reviewed units.
   Activate the reviewed workers first, then the controller and portal.
   The release uses separate state and code roots so rollback can restore
   the prior services.
5. Verify mounted identity and authenticated inventory before jobs. Run
   permissions, cold/warm reuse, cancellation, single recovery, DDP recovery
   and service startup checks on isolated jobs. If acceptance fails, stop
   pilot admission, verify descendants have quiesced, and run the reviewed
   rollback. Preserve jobs, caches, checkpoints and DB snapshots. Use the
   NFS-specific rollback separately if NFS changes are in scope.

See the [readiness and backup record](60-readiness-closeout.md) and
[v8 release commands and rollback](64-v8-pilot-deployment.md#commands-and-rollback).
An earlier pilot attempt exposed a real permissions bug: a restrictive service
umask made a new object prefix `0700`, preventing NFS traversal. The v8 registrar
opens and verifies the publisher-owned directory, then explicitly sets and
checks `0755`. Object files remain `0444`. This is a useful example of why
Pi-less tests and live verification are separate acceptance steps.

### Read-only preflight for the existing pilot

From the controller, expect two local `active` lines and one `active` line
plus a read-only NFSv4.1 mount on each Pi. The SSH aliases are pinned here to
the reviewed LAN addresses.

```bash
systemctl is-active dl-hybrid-controller.service dl-hybrid-portal.service
ssh -n -o BatchMode=yes -o ConnectTimeout=6 -o StrictHostKeyChecking=yes -o HostName=192.168.10.150 pi02 \
  'systemctl is-active dl-hybrid-node.service && findmnt -n -t nfs4 -T /srv/mlnfs/inputs -o SOURCE,FSTYPE,OPTIONS'
ssh -n -o BatchMode=yes -o ConnectTimeout=6 -o StrictHostKeyChecking=yes -o HostName=192.168.10.101 pi03 \
  'systemctl is-active dl-hybrid-node.service && findmnt -n -t nfs4 -T /srv/mlnfs/inputs -o SOURCE,FSTYPE,OPTIONS'
```

Use the [pilot portal](http://192.168.10.214:8081/) from the private LAN.
The mount command reads system metadata. For content verification and
write-denial evidence, use the already recorded public TEST receipts in
the [supervisor runbook](14-supervisor-demo.md#recorded-evidence-commands).

### Troubleshoot by layer

| Symptom | Inspect first | Safe conclusion or next action |
|---|---|---|
| Portal accepts an upload, but it never queues | Preparation state and controller journal | A submission can be durably staged on the controller while manifest binding or worker environment preparation is still pending. Fix the preparation error before retrying. |
| Agent is online, but cold staging reports a mount or permission error | Exact NFS source/options, mount identity and trusted publisher ownership | A healthy agent can have an unavailable input mount. Review the guard and export, including directory traversal permissions. Keep the share read-only. |
| Inventory looks stale | Worker liveness, current session and last full report | The scheduler can still use the resource baseline for otherwise eligible workers. A fresh signed report restores locality eligibility. |
| Staged bytes are zero | Cache-hit bytes and the authorized manifest | A warm job may have reused every input. Generated or empty inputs can also explain a zero transfer, so check both metrics. |
| Fetch reports a space or quota error | Local cache, parts, quarantine, workspace space and pins | Review capacity. A maintenance preview is the appropriate way to inspect local eviction candidates. Preserve active work and authoritative inputs. |
| Recovery waits after a rank failure | Checkpoint head, reservation, lease and per-rank progress | A DDP group needs its full saved world size and verified restore acknowledgements. A stale or incomplete checkpoint cannot satisfy that gate. |

## 5. Present it to the supervisor

### Before screen sharing

Open this guide at the architecture diagram, the pilot portal, and the
[ten-minute runbook](14-supervisor-demo.md). Keep the v8 evidence table and
recorded queries ready as fallback. Sign in with a dedicated demo account
before screen sharing if one has been provisioned. Use only its own test jobs.
The recorded route through the talk works without a login or live submission.

![Actual v8 portal sign-in page with blank credentials](14-pilot-sign-in.png)

### Ten-minute script

| Time | Show | Explain |
|---|---|---|
| 0:00–1:00 | Portal and problem statement | “A student submits code and data. Recopying every input on every job or retry wastes network traffic. We keep authoritative inputs on the controller and reuse verified objects on each Pi.” |
| 1:00–3:00 | Architecture diagram | Trace the upload, SHA-256 manifest and NFS input path. Then follow the signed inventory arrow back to local SQLite. Explain resource filters and the missing-byte tie-breaker. |
| 3:00–5:00 | Optional short regression job, or a saved completed job | Open **Input preparation** and point to staged bytes versus cache-hit bytes. Show the private attempt and the results ZIP. Move on if the job is still queued. |
| 5:00–6:30 | Recorded cold/warm comparison | “The cold job staged 4,024 B. Each warm worker reused 4,024 B and staged 0 B. The units are application payload bytes.” |
| 6:30–8:30 | Single-worker and DDP recovery receipts | Show pi03 to pi02 at step 25, then both ranks resuming at step 11 and matching the final model hash. Use the saved evidence during the presentation. |
| 8:30–9:30 | Security and limits | Explain read-only NFS, local SQLite, protected trainer inputs, controller SPOF, and pi01 deferral. Distinguish service recovery from a physical reboot or power recovery. |
| 9:30–10:00 | Research claim and next step | “We validated a verified, resource-aware input pipeline and checkpoint recovery on two physical workers.” Identify three-worker validation and a controlled cluster performance comparison as follow-up work. |

For the optional live job, select **Neural-network regression**, **Single
worker**, and **PyTorch CPU** in **Submit training**. Keep the example’s
resource values and checkpoint settings. Use an idle, approved demo window.
The command field accepts this JSON argument list:

```json
["python", "train.py", "--steps", "30", "--batch-delay", "0.03"]
```

A repeat may already be warm. Present that run as live behavior and use the
saved cold receipt for the cold comparison. For recovery, show the saved
before-and-after evidence instead of interrupting an agent during the meeting.

### Likely questions

| Question | Suggested answer |
|---|---|
| What is your contribution? | The application combines immutable input versions, authenticated worker inventory, verified missing-byte scheduling, staging barriers and lease-fenced ML recovery. Linux NFS supplies the shared input transport. |
| How do you know what each Pi has? | The Pi reports exact verified hashes and sizes. The controller compares its fresh inventory with the job manifest. The Pi verifies the actual file again before training. |
| Who writes to NFS? | The trusted controller publisher writes to its local filesystem. The worker’s NFS mount is read-only. Student uploads go through the portal and training writes to private outputs. |
| What happens if a file changes or a report goes stale? | Changed content gets a new hash. Stale inventory removes locality preference. Local verification catches missing or corrupt replicas before launch. |
| Why not place the job on the fullest cache? | Only job-specific matches save transfer. Resources, queue fairness and reservations come first. |
| What if the laptop goes down? | Worker cache data persists, but the controller owns coordination, the DB, NFS and committed checkpoints. Controller availability remains a single point of failure. |
| Did you test three Pis and Wake-on-LAN? | The deployed pilot passed on pi02/pi03. Three-Pi execution and power recovery are open. A lab rollout should verify each host and use a separate reviewed, rate-limited wake plan with a readiness check. |
| How much faster is it? | The warm acceptance jobs eliminated 4,024 B of new input payload each. The recorded runs establish cache reuse and recovery. A controlled physical speedup study is still needed. |

# Monitoring Lab — persistent agent instructions

Established: 2026-11-18 (Asia/Dhaka). Applies to everything under `monitoring-lab/`.

## Read before work

Before every development session, recover context in this order:

1. Read this AGENTS.md.
2. Read `docs/HANDOFF.md`.
3. Read `docs/STATUS.md`.
4. Read `docs/ROADMAP.md`.
5. Read `docs/ARCHITECTURE.md`.
6. Read `docs/API_CONTRACT.md` and `docs/DECISIONS.md` when relevant to the phase.
7. Inspect the actual source files involved; also consult PROJECT_CONTEXT,
   METRICS_CATALOG and the latest phase handover for relevant evidence.
8. Check the current Git working tree and preserve existing changes.
9. Run relevant existing tests when practical and within the isolation boundary.
10. Identify the exact assigned phase before editing; a protocol-only update does
    not authorize the next implementation phase.

Source code and test results override contradictory documentation; record and
correct the discrepancy. Distinguish source-verified behavior, historical reports,
proposals and unknowns. Never invent an existing API or metric.

## During development

- Work only on the assigned phase; keep changes small and modular.
- Do not silently modify previous phase contracts. Document an explicit change,
  rationale, compatibility impact and relevant decision before relying on it.
- Write tests for implemented behavior; prefer functional work over placeholder UI.
- Keep the monitoring project independently runnable as implementation progresses.

## Isolation and authorization

- The enclosing `distributed-dl-system/` is strictly READ-ONLY, except this new
  `monitoring-lab/` directory. Create and change files only inside this directory.
  This location is an isolated project boundary, not an authorization to edit its parent.
- Preserve all existing changes, including untracked files. Never reset, clean,
  migrate, initialize, repair, or otherwise modify existing databases or services.
- Never modify the original student/admin website, its assets, cookies, session
  keys, accounts, role grants, deployment, or configuration.
- Do not deploy/install on Pis, SSH to administer them, mount/unmount NFS, restart
  services, submit/stop jobs, renew leases, enroll caches, or publish MQTT commands.
- No destructive commands. No automatic commit, push, deployment, or integration.
- Execute only the phase explicitly requested. Phase0 was documentation only; its
  historical no-implementation boundary is unchanged. Phases0–5/7/8/9/10 passed their
  recorded scopes. Interrupted Phase6 was explicitly resumed after Phase10 (2026-11-29,
  ADR-064–066) and is now COMPLETE_VERIFIED for demo recovery/power/alerts acceptance.
  All phase statuses refer to tested scope, not blanket production/hardware readiness.
- Completed Phase6 provides /recovery,/power and /alerts. Global operations are demo-admin
  only with CSRF for writes; live/hybrid simulation/data access and controls disabled.
  Actual electrical/ESP32 state remains unknown, and no real power transport exists.
  Preserve later-phase hardening/owner adapters/provenance. Only /checkpoints,/settings
  remain unrelated placeholders. STOP after Phase6; no new integration/deployment.
- Read docs/INTEGRATION_GUIDE.md,DEPLOYMENT.md,TEST_RESULTS.md,LIMITATIONS.md before future
  operational/integration work. No original auth/sidebar/proxy/public exposure installed.
  Hardware/private application checks remain pending as STATUS/HANDOFF specify.
- Future integration is a design boundary. Phase 10 does not authorize integration.

## Permanent product rules

- Independent React + TypeScript frontend, Flask backend, and monitoring-owned SQLite.
- Public application origin: `http://127.0.0.1:8091`; localhost-only demo is the default.
  Serve production frontend assets from Flask on the same port. Any development
  server must also be loopback-only and explicitly documented.
- Demonstration must work without Pis, NFS, an original database, MQTT, or internet.
  Demo mode must create no live collectors or external connections.
- Live mode requires explicit operator configuration. Source paths/endpoints are
  allowlisted configuration, never user-supplied URLs or arbitrary SQL/paths.
- Real read-only measurements retain their source and timestamps. Simulated,
  measured, derived, stale, and unavailable data must be distinguishable at every
  API, storage, visualization, and export boundary. Never substitute demo values
  for failed live reads or interpret missing data as zero.
- Monitoring is observation only. Even GET is not automatically side-effect-free:
  review source semantics, bound reads, and prove external storage stays unchanged.
- Preserve student/admin boundaries server-side. Students see only their owned
  jobs and approved aggregate node capacity. Detailed infrastructure, global
  job/cache/recovery records and diagnostics are admin-only. Deny unmapped owners.
- Phase 2 demo identities are synthetic allowlist choices, never live principals.
  Existing demo data routes remain disabled in live mode; Phase8 actual data uses
  the separate /live API and independent tokens. Preserve student owner filtering and
  server-withheld processes/storage/NFS/logs unless demo-admin is explicitly chosen.
  No frontend random data; use shared backend snapshot_at and preserve chart gaps.
- Phase 3 NFS infrastructure APIs require demo-admin on the server. The NFS replay
  is independent of cluster resource fixtures and never establishes real Pi health.
  Preserve per-mount/source/namespace/epoch counter identity, exact integer counters,
  timestamped delta windows, missing/reset gaps and covered/selected mount counts.
  READ/WRITE payload is never NIC traffic. RTT and retry fractions use weighted
  counter deltas, not averages of per-mount means. Phase3 replay activates no live collector; Phase8 requires explicit configuration.
- Cache coverage needs a bound immutable manifest and fresh verified inventory.
  Whole-file evidence must match digest/size; chunk evidence must match trusted
  manifest chunk digest/range and verification. Union overlaps and deduplicate
  aliases/shared content. Claimed bytes or progress do not prove partial coverage.
  Unknown totals remain null; proven lower bounds must be labeled separately.
- Application cache, Linux FS-Cache and NFS storage are distinct provenance layers.
  Never sum their storage/hits/savings. Kernel cache reads/writes are not lookup
  hits/misses. Savings estimates describe a stated logical reuse assumption, never
  measured network reduction. Phase9 uses a separately namespaced actual-record snapshot adapter; see LIVE_APPLICATION_DATA.
- Job/attempt/rank ownership applies to counts, details, history, checkpoints,
  recovery events and logs; cross-owner jobs return404. Global scheduler traces
  require admin. Phase9 provides owner-scoped actual snapshots; unavailable scheduler traces stay NOT_INSTRUMENTED.
- Keep attempt histories separate. DDP coordinator metrics are not fabricated
  global reductions; full-group throughput needs every rank's aligned sample
  counters. Never infer synchronization metrics. Candidate/copied checkpoints are
  not committed/restored; incomplete DDP groups cannot be committed recovery sources.
- Scheduler reasons, eligibility and constraints are recorded evidence only.
  Missing trace fields stay not recorded; never rerun a selector to reconstruct
  history. Transfer estimates retain their recorded application-cache snapshot
  and explicit per-worker copy assumption. No actual historical reason is invented.
- Experiments must preserve owner, immutable dataset/workload/protocol/conditions and
  provenance. User-reported inputs are unverified; never merge them with simulation.
  Percentage improvements require compatible cohorts, full metric coverage and a
  positive baseline. Demo reports carry SIMULATED; exports enforce the same scopes.
- Never deserialize PyTorch/pickle state for monitoring; use bounded JSON metadata.
  Never import legacy application modules just to read data: helpers may migrate,
  change journal modes, write files, reconcile caches, or start threads.

## Testing and completion

- Current checks: from `frontend/`, run `pnpm build` and `pnpm test`; from this
  project root run `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m unittest discover -s tests -v`.
  Build first; lifecycle tests need loopback socket permission and no existing
  Monitoring Lab instance. See README for PNPM_BIN/PATH overrides on this host.
- pnpm 11 uses `frontend/pnpm-workspace.yaml` for local store/cache, not .npmrc.
  Install with `--config.stateDir="$PWD/../.cache/pnpm/state"` from frontend.
  Always set pip cache/temp inside this project as documented; never use parent venv.

- Keep test fixtures, databases, caches, bytecode, build products, logs and evidence
  under this project. Tests must not contact Pis or real MQTT or use original DBs.
- Use disposable monitoring-owned fixtures; test source failure, stale data,
  provenance, tenant filtering, forbidden methods, and default offline behavior
  when the relevant implementation exists. Do not claim tests that were not run.
- Read-only SQLite access must account for WAL/SHM side effects. Prefer an already
  consistent operator-supplied snapshot in this project. Never use `immutable=1`
  on an actively written original database or copy its main file alone in WAL mode.
- Record baseline original-source hashes/status before work and compare afterward.
  Do not run parent project test/setup tools unless separately requested and proven
  to obey the no-write boundary; they can write runtime state even on import.
- Run checks appropriate to the phase, record exact commands and results, and
  distinguish current checks from earlier repository reports. Document failures
  and limitations honestly; do not label missing runtime verification as a pass.
- At the end of EVERY session, run relevant tests; record exact commands and which
  checks passed, failed or were not run. Update `docs/STATUS.md`, `docs/ROADMAP.md`
  and `docs/HANDOFF.md`; update DECISIONS when needed and API_CONTRACT when changed.
  Keep HANDOFF approximately 150 lines maximum and sufficient without chat history.
- Create or update `docs/handovers/phase-XX.md` for the assigned phase at every
  session end, including incomplete sessions. Preserve historical evidence with
  dated follow-up entries; this supersedes the earlier completion-only report rule.
- Each phase handover MUST include: phase objective; completion status; features
  implemented; files created/modified; API changes; database changes; tested commands
  and outcomes; known issues; unverified assumptions; remaining tasks; exact next
  step; and whether original project files changed (must be none).
- Stop at the phase boundary and report the next action without starting it.

## Required phase statuses

Use only these phase/task status values in STATUS, ROADMAP and current handovers:

- `NOT_STARTED`: work has not begun.
- `IN_PROGRESS`: assigned work has begun and remains incomplete.
- `BLOCKED`: a concrete dependency prevents progress; state the dependency and next action.
- `COMPLETE_VERIFIED`: all acceptance criteria have been tested successfully,
  with commands/results recorded. Documentation alone cannot establish runtime success.

If criteria are incomplete, failing or untested, do not mark COMPLETE_VERIFIED.
Record individual incomplete tasks explicitly; separate check outcomes (PASS/FAIL/
NOT RUN) from phase status. Keep source telemetry status enums unchanged.

## Context or execution budget exhaustion

Stop starting new work when context or execution budget is running out. Prioritize
saving the current state to HANDOFF, STATUS and the phase handover, including
partial changes, exact last checks, incomplete acceptance criteria and next action.
Use IN_PROGRESS or BLOCKED as appropriate. Never claim an incomplete phase finished.

## Git checkpoint safety

Never commit or push without explicit user authorization. At session end, report
a suggested commit message and the files changed by that session so the user can
create a checkpoint after verification. Do not include unrelated pre-existing work.

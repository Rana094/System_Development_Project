# Phase 00 completion report — inspection and persistent memory

Completed: 2026-11-18, Asia/Dhaka. Scope: documentation only.
Phase 0 COMPLETE_VERIFIED; stopped before Phase 1. No application implementation or startup.

## Actual inspected findings

- Existing service entrypoints/modules, configuration, browser assets, storage
  schemas, checkpoint/trainer code, role checks and remote recovery files were read.
  PROJECT_CONTEXT records the detailed paths and observed payloads.
- Frontend: Flask static HTML/vanilla JS/custom responsive CSS. Backend: Flask,
  requests, psutil and optional Waitress; declared requirements inspected.
- Worker health/resources GET schemas include CPU/memory/root disk/network/thermal/
  slot/GPU state; memory/disk fields named GB are rounded GiB. Raw jobs/lease data
  require filtering. Existing checkpoint GET can have trusted-service side effects.
- SQLite jobs/attempts/ranks/reservations/leases and fair owner queue/resource
  scheduling are implemented. Controller/recovery reader helpers can write/init state.
- SHA-256 manifests/datasets and cache inventory schemas exist. Cache polling is
  authenticated, freshness/epoch/sequence-bound and mutating; do not reuse it.
- Checkout storage defaults to legacy/cache-off. NFS config selects pi02/pi03;
  pi01 LAN address is unknown. Original docs report a separate two-worker v8 pilot,
  not verified active here. NFS stages trusted inputs into local cache/workspaces.
- Original portal enforces owner-scoped custom jobs, cookie sessions/CSRF, explicit
  admin grants and admin-only storage/power views. Worker endpoints lack that tenant policy.
- Built-in .pt, SDK .dlckpt and DDP .ddpckpt formats and JSON timing/recovery events
  were inspected. No universal arbitrary-training metric schema exists.
- ESP32 source/firmware/mock+MQTT adapters exist in pre-existing working changes;
  prior report leaves real hardware and target-build verification pending.
- Existing DB/WAL/SHM and storage directories were observed by filename only;
  no database contents/accounts/keys, running services or devices were inspected.

## Created documents

1. `monitoring-lab/AGENTS.md`
2. `monitoring-lab/docs/PROJECT_CONTEXT.md`
3. `monitoring-lab/docs/ARCHITECTURE.md`
4. `monitoring-lab/docs/ROADMAP.md`
5. `monitoring-lab/docs/STATUS.md`
6. `monitoring-lab/docs/DECISIONS.md`
7. `monitoring-lab/docs/API_CONTRACT.md`
8. `monitoring-lab/docs/METRICS_CATALOG.md`
9. `monitoring-lab/docs/HANDOFF.md`
10. `monitoring-lab/docs/handovers/phase-00.md` (this report).

The `docs/handovers/` directory now holds one permanent report for the only completed
phase. Future reports are created on phase completion, not speculative placeholders.

## Decisions

ADR-001–015 in DECISIONS establish isolated nested project ownership, the required
React/TypeScript/Flask/local SQLite stack, loopback port 8091, default offline demo,
explicit live opt-in, per-sample provenance, observation-only behavior, separate auth
and owner mapping, no source imports, snapshot-first DB safety, namespaced API,
JSON-only checkpoint monitoring, evidence levels, bounded polling/retention and phase gates.
All architecture/API/metric intervals/package paths remain proposals, not built features.

## Validation and exact commands

Read-only inspection used `pwd`, `rg --files`, targeted `sed`/`cat`/`rg`, directory
metadata listing, `git status --short`, and Python standard-library AST parsing
(without importing existing modules). No original test runner or module entrypoint ran.

Documentation check, run from the enclosing repository root:

```bash
python3 - <<'PY'
from pathlib import Path
import json, re
root = Path('monitoring-lab')
required = ['AGENTS.md', 'docs/PROJECT_CONTEXT.md', 'docs/ARCHITECTURE.md',
            'docs/ROADMAP.md', 'docs/STATUS.md', 'docs/DECISIONS.md',
            'docs/API_CONTRACT.md', 'docs/METRICS_CATALOG.md',
            'docs/HANDOFF.md', 'docs/handovers/phase-00.md']
assert all((root / name).is_file() for name in required)
assert (root / 'docs/handovers').is_dir()
files = sorted(p for p in root.rglob('*') if p.is_file())
assert len(files) == 10 and all(p.suffix == '.md' for p in files)
lines = len((root / 'docs/HANDOFF.md').read_text().splitlines())
assert lines <= 150, lines
links = 0
for path in files:
    text = path.read_text()
    assert text.strip(), path
    assert sum(line.startswith('```') for line in text.splitlines()) % 2 == 0, path
    for target in re.findall(r'\[[^\]]+\]\(([^)]+)\)', text):
        if '://' in target or target.startswith('#'):
            continue
        assert (path.parent / target.split('#')[0]).resolve().exists(), (path, target)
        links += 1
examples = re.findall(r'```json\n(.*?)\n```', (root / 'docs/API_CONTRACT.md').read_text(), re.S)
assert len(examples) == 3
for example in examples:
    json.loads(example)
print(f'PASS: {len(files)} required Markdown files; HANDOFF {lines} lines; {links} links; {len(examples)} JSON examples')
PY
```

Result: PASS — 10 Markdown files, HANDOFF 98 lines, 9 valid local links and
3 parseable API JSON examples — after correcting the validator to count fence lines rather than
literal fence strings inside its own quoted script. Documentation checks only;
no runtime feature/test success is claimed.
The source/status isolation check separately compared SHA-256 hashes for all 482
pre-existing tracked/untracked nonignored source files and the initial Git status
with final results, excluding only new monitoring-lab paths. Result: PASS; zero
changed/deleted baseline files and no added paths outside monitoring-lab.
This fingerprint excludes ignored runtime files and is not a complete disk audit.
No command was used that writes original services/databases; no connections to
SQLite, workers, MQTT, NFS or deployment tools occurred.

Initial check failure: naive Markdown fence counting flagged its own quoted code;
the validator was corrected and all final checks passed. No application tests failed.
Original regression tests, app builds,
service launch, database queries, network/integration and hardware tests: NOT RUN.
Original reports' earlier results are explicitly identified as historical evidence.

## Pre-existing changes preserved

Initial Git status had 10 modified tracked files:

```text
.gitignore
README.md
config/README.md
controller/portal_static/index.html
controller/portal_static/portal.js
controller/student_portal.py
docs/README.md
hybrid_storage/checkpoint_publication.py
tests/test_checkpoint_publication.py
tools/run_tests.py
```

It also had 20 untracked status entries:

```text
config/power-mosquitto.example.acl
config/power-mosquitto.example.conf
config/power-mqtt-requirements.txt
config/power-recovery.env.example
config/power-recovery.example.json
controller/portal_static/power.css
controller/portal_static/power.js
controller/power_api.py
controller/power_config.py
controller/power_recovery.py
controller/power_repository.py
controller/power_transport.py
docs/remote-recovery-verification.md
docs/remote-recovery.md
docs/storage/65-hybrid-nfs-implementation-guide.md
firmware/
tests/test_power_portal_deploy.py
tests/test_power_recovery.py
tests/test_power_ui.cjs
tools/deploy_remote_recovery_portal.py
```

These are the user's pre-existing work, not changes created by Phase 0.

## Unknowns and integration constraints

Current running release/profile/endpoints, worker reachability, pi01 hybrid readiness,
installed DB schema/permissions/WAL behavior, NFS I/O, clock alignment and 8091 port
availability remain unverified. Monitoring account provisioning/owner mapping and
safe authenticated read access need future work. Process-local telemetry export and
arbitrary trainer metric availability are conditional. ESP32 hardware remains unproven.

Live adapters must never change original state or deploy to workers. A stable
operator-supplied snapshot is preferred to a direct DB connection; never call
legacy helpers or use immutable mode against an active WAL DB. No shared auth keys,
original website changes, integration, power control, destructive commands or Git publication.

## Exact next phase

**Phase 1 — Independent project foundation**, only after a new explicit user request:
read all persistent documentation, scaffold monitoring-owned dependencies/project
structure, minimal Flask/config/health and React/TypeScript build path, prove default
127.0.0.1:8091 behavior with isolated fixtures, update memory and create phase-01.md.
Do not start Phase 1 now; demo engine, dashboard and collectors belong to later phases.

**Existing source files modified by this phase: NONE.**
All 10 created files are inside monitoring-lab. No commit or push was performed.

## Protocol follow-up session — 2026-11-18, Asia/Dhaka

This dated entry preserves the original Phase 0 evidence above. It supersedes the
earlier completion-only handover timing: create/update the assigned phase report
at every session end, including IN_PROGRESS or BLOCKED sessions.

### Phase objective

Persist the user's mandatory context recovery and handover protocol as Phase 0
documentation maintenance. Do not begin Phase 1 or change product contracts.

### Completion status

Phase 0: COMPLETE_VERIFIED on documentation/static acceptance criteria only.
Phases 1–10: NOT_STARTED. Runtime implementation remains absent.

### Features implemented

Persistent ordered session recovery; source/test precedence; assigned-phase-only
work; behavior testing; mandatory per-session memory/handover updates; explicit
phase status vocabulary; budget-exhaustion state saving; Git authorization and
suggested-checkpoint reporting. These are agent instructions, not application features.

### Files created/modified

Modified this follow-up session only (all relative to monitoring-lab):
`AGENTS.md`, `docs/STATUS.md`, `docs/ROADMAP.md`, `docs/DECISIONS.md`,
`docs/HANDOFF.md`, `docs/handovers/phase-00.md`. No new files.
ADR-016 records the protocol change; original phase objectives/acceptance are unchanged.

### API changes

None. API_CONTRACT.md is unchanged. Phase status vocabulary does not change metric
freshness/source enums or original API payloads.

### Database changes

None. No database opened, created, migrated or modified.

### Tested commands and outcomes

The original documented Phase 0 validator above passed before this follow-up and
was rerun after changes. It verifies 10 Markdown files, local links, JSON examples
and HANDOFF <=150 lines. Additional protocol consistency check:

```bash
python3 - <<'PY'
from pathlib import Path
import re
root = Path('monitoring-lab')
agents = (root / 'AGENTS.md').read_text()
agents_plain = ' '.join(agents.split())
roadmap = (root / 'docs/ROADMAP.md').read_text()
status = (root / 'docs/STATUS.md').read_text()
handoff = (root / 'docs/HANDOFF.md').read_text()
report = (root / 'docs/handovers/phase-00.md').read_text()
states = re.findall(r'^## Phase (\d+) .* — (\w+)$', roadmap, re.M)
assert states == [('0', 'COMPLETE_VERIFIED')] + [(str(n), 'NOT_STARTED') for n in range(1, 11)], states
for document in (agents, roadmap):
    for value in ('NOT_STARTED', 'IN_PROGRESS', 'BLOCKED', 'COMPLETE_VERIFIED'):
        assert value in document
for document in (status, handoff, report):
    assert 'COMPLETE_VERIFIED' in document and 'NOT_STARTED' in document
sections = ('Phase objective', 'Completion status', 'Features implemented',
            'Files created/modified', 'API changes', 'Database changes',
            'Tested commands and outcomes', 'Known issues', 'Unverified assumptions',
            'Remaining tasks', 'Exact next step', 'Whether original project files changed')
for section in sections:
    assert '\n### ' + section + '\n' in report, section
assert 'every session end' in agents_plain.lower() and 'incomplete' in agents_plain
assert 'execution budget is running out' in agents_plain
assert 'Never commit or push without explicit user authorization' in agents_plain
assert 'ADR-016' in (root / 'docs/DECISIONS.md').read_text()
print('PASS: 11 phase statuses and 12 required handover fields; protocol consistency')
PY
```

Final checks: PASS for document validation, protocol consistency and source/status
isolation. Exact numeric outputs are recorded in current STATUS/HANDOFF.
The initial protocol-validator run failed on wrapped/capitalized instruction text;
whitespace/case normalization corrected the validator, and its final rerun passed.
No application test failure occurred. Application/original regression/network/hardware
tests: NOT RUN; no implementation changed and original tests can violate isolation.
The SHA-256 comparison uses this session's fresh 492-file baseline (482 existing
source files + 10 monitoring documents); only the six listed documents changed.
No original files added/changed/deleted and pre-existing Git status was preserved.
Ignored runtime files are outside the fingerprint scope, as in the original audit.

### Known issues

No runtime monitoring application exists. Existing dirty original files are user
work and remain untouched. Historical source/default/deployment differences and
live SQLite/WAL safety constraints remain as recorded above.

### Unverified assumptions

No additional runtime assumptions were verified. Actual installed endpoints,
database/profile permissions, hardware health and port 8091 remain untested.

### Remaining tasks

All Phase 1–10 implementation remains NOT_STARTED. Continue applying the mandatory
protocol at every future session, including partial or blocked sessions.

### Exact next step

Wait for an explicit user assignment of Phase 1 — Independent project foundation.
Recover context and inspect relevant source/Git/tests before starting that phase.

### Whether original project files changed

NONE. Only the six monitoring-lab documents listed above changed this session.
No original services/databases/website changes, Pi deployments, commits or pushes.

Suggested checkpoint message: `docs(monitoring): enforce session recovery and handover protocol`.

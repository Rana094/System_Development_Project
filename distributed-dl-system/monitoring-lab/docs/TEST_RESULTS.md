# Acceptance and performance evidence (Phase10 history; current Phase6 completion)

Updated2026-11-29, Asia/Dhaka. Scope: independent monitoring-lab hardening and future
integration preparation. No original project test/setup command, original DB import/open,
real Pi call, deployment, website/auth/schema change, commit or push. All state under var.
Final review acceptance is separate from feature completeness; see LIMITATIONS readiness.

## Acceptance gates

1. Every original10route plus3added routes tested; functional views or explicitly truthful
   placeholder/permission state, no blank/crashing/mislabeled live fallback.
2. Offline demo/default startup, unavailable-node live, separate hybrid, response schemas,
   DB persistence/history, failure/reset/missing/cache/job/alerts/report/export checks pass.
3. Source/role/owner/CSRF/collector-auth/Host/method/path/secrets/control isolation holds.
4. Local performance/size/retention inspected and clear bottlenecks improved; unavailable
   Pi overhead/private production verification reported NOT RUN, never fabricated.
5. Integration/deployment/test/limitation docs and current memory updated; original hashes
   unchanged; no integration/deployment performed. Unfinished Phase6 not relabeled complete.

## Commands and results

From monitoring-lab, with this host's runtime overrides:

```bash
export PATH="/home/rana/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin:$PATH"
export PNPM_BIN=/home/rana/.cache/codex-runtimes/codex-primary-runtime/dependencies/bin/fallback/pnpm
"$PNPM_BIN" --dir frontend build
"$PNPM_BIN" --dir frontend test
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m unittest discover -s tests -v
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m unittest discover -s tests -p test_hardening.py -v
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python scripts/measure_monitoring.py
git diff --check
```

Baseline211Python/114frontend and77module build PASS. Focused final25hardening tests PASS.
Final full regression **236Python PASS** (16.424s), **115frontend PASS**, production
build/typecheck **77modules PASS**, documentation/diff/isolation **PASS**. No skips or
remaining failed tests. Full Python includes25new hardening tests and3documentation tests. Logs var/phase-10/{baseline-python,
baseline-frontend,baseline-build,hardening,python,frontend,build}.log. Runtime versions
Flask3.1.2,Werkzeug3.1.9,Waitress3.0.2,python-dotenv1.2.1 match checked locks.

New tests cover all13SPA routes; envelopes/errors; offline/no transport demo; Host/
forwarded/CORS/CSP/secret paths/public binds; Unicode CSRF; visible-ASCII bearer tokens;
sidecar wildcard refusal before sampling; read transactions/query_only/no write reservation;
unavailable collectors/backoff/skip executor; warning/critical/duration/hysteresis/dedup/
resolution/ack/escalation/missing/stale/epoch/revision/persistence; all8rules/offline events;
demo recovery idempotency and real electrical unknown; live/hybrid actions denied before
DB; injection/role/CSRF; bounded synthetic gzip reset/schema negotiation; consistent private
monitoring backup/no overwrite/original-path denial; exports/provenance/no DB writes.
Existing suites retain node stale/offline/history, NFS counter reset/partial coverage,
whole-file/chunk/cache metadata limits, private snapshot owner separation, job detail/ranks/
checkpoint/recovery, imports/exports/comparison validity and real owned process lifecycle.

## Browser checks (real local browser, loopback sources only)

PASS: original /,/nodes,/jobs,/scheduler,/checkpoints,/recovery,/cache,/nfs,/power,/settings,
and added /experiments,/reports,/live. All navigation/deep links rendered. Four original
routes are verified **placeholders**, not functional acceptance for those unfinished features.
Admin scheduler, cache/NFS; DDP job102 detail/rank/history/checkpoint/unavailable sync;
reports with SIMULATED and CSV/JSON links observed. Student restricted infrastructure
states observed. NFS24h/counter-reset charts and keyboard sample/table interaction passed.

Live preview8192 with3unavailable127.0.0.1fixture origins:configured3, reachable0, fresh0,
CPU/RAM Unavailable, failure/backoff, no demo fallback, power unknown. Independent token
required and cleared. Hybrid8191 showed synthetic overview separately from authenticated
actual unavailable sources. Demo8091 had no polling/Pi requirement. Same-host cookie mode
mismatch reboots student identity as designed; cookies do not isolate by port.

Desktop1280x900:content width1265<=viewport1265. Mobile390x844:375<=375, menu navigation
and hybrid actual view PASS. No console warning/error in final demo inspection. Before
optimization24h NFS6charts/1734points/9212DOMnodes; after3968nodes (~57% fewer), still6charts/
1734points. Expanding1accessible table gives289rows, hidden tables0rows. No frame-time/FPS
claim: automation observed loading then completion, not a browser rendering profiler.

Evidence:var/phase-10/browser-results.json,demo-final.png,nfs-final-desktop.png,
live-unavailable.png,hybrid-mobile.png. Temporary tab closed, viewport reset, preview
infra tokens cleared, three owned foreground servers stopped; no original process signaled.
Browser locator timeouts during mobile hidden-nav/cookie mode changes were resolved using
fresh AX state/native actions; they did not demonstrate application failures.

## Performance measurements (local laptop only)

Reproducible script scripts/measure_monitoring.py creates fresh DBs/loopback children,
3deliberately unavailable127.0.0.1origins and local Linux sampler. n=8sequential requests/
endpoint; p95 with8samples is maximum, not a statistically robust SLO. Idle observation
3s after1.5s warmup, /proc ticks/RSS; zeros mean below tick resolution, not zero work.
Synthetic burst read load can use~75–96% of one core; it is not normal idle polling CPU.
No concurrent/long-duration soak. JSON:var/phase-10/performance/latest.json, prior result
before-gzip.json; exact per-endpoint sizes/latencies retained there.

| Measured item | Demo | Live unavailable fixtures | Hybrid unavailable fixtures |
|---|---|---|---|
| Warm idle CPU (% one logical core, short sample) |0.00|0.00|0.33|
| Initial RSS |34.93MiB|38.62MiB|39.39MiB|
| RSS after sequential reads |40.11MiB|38.62MiB|39.51MiB|
| Fresh own DB size |120KiB|112KiB|120KiB|
| Seeded experiments |12|0|12|

Demo API median latency:overview~3ms,NFS snapshot~4ms,cache~3ms,job detail~5ms,
alerts/reports~3ms.24h NFS history n8 median159ms,max172ms,~1,911,213bytes decoded.
Negotiated gzip85,206wire bytes (~95.5% smaller), single measured gzip request177ms.
No decoded fields/gaps changed. Compression only bounded **synthetic** history >=64KiB;
private actual records/auth not compressed. Browser still parses decoded payload size.

Local sampler n10 median2.00ms,max3.43ms,CPU2.21ms/sample,~2230JSONbytes,zero NFS mounts.
This local host is not a Pi and not NFS workload evidence. **Pi collector overhead NOT RUN**
(no deployment permitted). Cold first sample/rate baselines differ from steady sampling.

Inspection:3workers*2legacy GETs/10s <=0.6requests/s initial steady budget; with sidecar
one extra/node <=0.9requests/s. Backoff10/20/40/60s per failed source; sources not due skip
executor creation entirely. /resources0.2s is blocking observation occupancy, not measured
CPU burn. APIs read cached live state; browser refresh does not trigger source collection.

Retention:120points/key in memory, restart loss; persistent experiments/alerts/simulator
and logs no automatic pruning/rotation. Fresh DB size not a growth limit. Read APIs now
use query_only/deferred transactions, avoiding unnecessary RESERVED write locks; concurrent
writer-reservation test passes. Backup API creates new recognized own-DB snapshot only.

## Phase review

| Phase | Reviewed outcome | Remaining boundary |
|---|---|---|
|0|Persistent source/assumption isolation and memory established|Historical findings not runtime health|
|1|Independent shell/startup/API/schema/lifecycle regression|Linux/local deployment only|
|2|Functional cluster/node demo/history/roles|Synthetic data|
|3|NFS demo/semantics/reset/gaps regression|No actual NFS server claim|
|4|Cache demo/file/chunk evidence/layers regression|Real chunks/hits unavailable|
|5|Job/scheduler demo/history/ownership regression|No reconstructed real reasons|
|6|Backend now exercised by Phase10 safety/lifecycle tests|UI absent; phase remains IN_PROGRESS|
|7|Persistent experiments/reports/import/export regression|User reports unverified, reports simulated|
|8|Live adapters/sidecar failure/auth/history regression|Historical pi01 proof; other Pi/sidecar/NFS pending|
|9|Owner-only snapshots/source failures/missing fields regression|Real private auth/publication NOT RUN|
|10|Current testing/hardening/performance/readiness review|No integration/deployment authorization|

## Failures, corrections and unrun checks

- Baseline all PASS. Initial new21tests:19PASS/1FAIL/1ERROR:installed trusted-host matcher
  rejected bracketed IPv6 reference; replaced with explicit raw Host parser and negative
  cases. Test-only deletion order violated FK; corrected child-first in disposable fixture.
- Initial optimization frontend115:113PASS/2FAIL:old notice assertion and test expecting
  collapsed table contents. Updated to honest notice and expanding data table before units.
  Final115frontend rerun PASS.
- Initial gzip test expected an aggregate null for one mount reset; other valid mounts
  correctly retained partial aggregate. Test narrowed to resetting pi01-scratch;25focused PASS.
- First performance command used the wrong working-directory prefix; corrected before
  local measurement succeeded. Initial1.2s CPU observation contaminated by startup replaced
  with documented warmup/3s sample; no extrapolated Pi result.
- Real Pis/collector overhead/private source auth/coherent production capture, public/TLS/
  embedding/SSO/prefix integration and cross-platform/IPv6 listener tests **NOT RUN**.
- Dependency versions checked; no external CVE scan or penetration-test certification.

No acceptance failure may be hidden by a COMPLETE_VERIFIED label. Final original-source
hash audit and changed-file manifest are recorded in handovers/phase-10.md and var/phase-10.


Final operational follow-up:backup_monitoring.py CLI on Phase10-owned browser-demo.sqlite3
created a new0600schema3backup122880bytes. A separately created restored-cli.sqlite3 copy
reopened successfully through factory and experiments API returned12records. No preexisting
user DB restored/overwritten. Source482hashes preserved,8new+32modified monitoring files
relative to session baseline; prior Phase9 dirty changes preserved. Full manifest/commands
in phase-10 handover; no remaining owned preview/service process or browser tab.


## Current resumed Phase6 acceptance — 2026-11-29

Explicit assignment after Phase10 completes the prior UI gap. Baseline236Python+115frontend
PASS; final250Python PASS18.318s,140frontend PASS4.65s (390total),83module production build/
typecheck PASS.14new backend tests,24new operations frontend cases plus1new route case.
No skips/remaining failures. Existing Phase10 alert-engine/safety regression retained.

Real HTTP startup now exercises scenario evaluation, acknowledgment and persisted record
across stop/restart. New tests cover catalogs/signals, power-vs-heartbeat separation,
checkpoint/migration distinction,idempotent retry/conflict/reopen,warning/critical/duration/
dedup,offline failure,ack filters/history/persistence,rule revision/config-vs-health,
missing/stale,invalid parameters/student/CSRF and live/hybrid deny-before-DB behavior.
UI tests cover all3routes,loading/error/provenance/retry-ID/role clearing,all8rules,
server filters,rule conflict+reload revision,boolean limits,ack/resolved history and
all disabled mode views. Highest API capabilities phase10 retained; UI flags nowtrue.

Browser PASS1280x900 and390x844, no overflow (1265<=1265desktop,375<=375mobile). Confirmed
power card changes do not affect connectivity/electrical unknown; recovery creates separate
checkpoint/copied/restored/migration events;15warning alerts,local ack,CPU82/revision2reload,
critical/offline evaluation and failure timeline. All6live/hybrid routes (recovery,power,
alerts) have disabled controls. Mode switch withholds privileged data from reinitialized
student. Final demo console no warnings/errors. Temp tabclosed,viewport reset,3own previews
stopped. No hardware contacted or external notification sent.

Commands from monitoring-lab:

```bash
pnpm --dir frontend build
pnpm --dir frontend test
pnpm --dir frontend exec vitest run src/operations/Operations.test.tsx
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m unittest discover -s tests -v
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m unittest discover -s tests -p test_operations.py -v
```

Use README/HANDOFF local Node PATH/PNPM_BIN if needed. Evidence under ignored
var/phase-06-completion/:baseline-{python,frontend}.log,python.log,frontend.log,build.log,
operations-{python,frontend}.log,browser-results.json,recovery-desktop.png,alerts-desktop.png,
alerts-mobile.png,hybrid-disabled.png; final isolation audit and manifest there as well.

Corrections:initial build4nullable-capability errors fixed with guarded routing; subsequent
build caught test-only unsupported getByRole exact option, removed. Initial frontend140
had136PASS/4FAIL from duplicate-text assertions and mistaken fixture alert ID after filter;
corrected queries/ID and tested actual rule-conflict reload rather than weakening behavior.
Final focused24/full140 PASS. No backend failure;14new/full250 PASS.

Phase6 completion does not add real power/ESP32/live alert instrumentation, original auth,
website integration, persistent live metric history, pruning or dependencies. Schema3
and existing checksums preserved. Two unrelated placeholders and existing real-source
limits remain in LIMITATIONS. Original482hashes preserved; full manifest:phase-06 handover.

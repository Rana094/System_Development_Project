# Remote Recovery software verification

18 November 2026, Asia/Dhaka. Implementation is in the source checkout. The
installed immutable hybrid pilot release was not deployed or restarted for this
change. No real MQTT power publish, ESP32 flash, or physical relay pulse occurred.

## Results

**181 unittest cases plus the standalone checkpoint regression script passed
across 16 selected test files.** Counts exclude repeated runs. This is selected
regression coverage, not a claim that every repository test was run.

| Area | Distinct checks | Result |
|---|---:|---|
| New recovery manager/API/transport/browser/native firmware policy | 27 | PASS |
| Existing student/admin/recovery/staging/hybrid portal | 70 | PASS |
| Scheduler policy/locality, queue and execution ownership | 52 | PASS |
| SQLite locking, protected service and deployment bundle | 18 | PASS |
| Group recovery and distributed dispatch | 14 | PASS |
| Standalone checkpoint regression | 1 script | PASS |

The new suite includes registry-derived nodes, separate real/simulated states,
online/unknown/disconnected blocking, explicit shutdown and displayed-mode
confirmation, no automatic pulses, active-request concurrency and cooldown,
cross-node user rate limits, command UUID/TTL/bounds, duplicate/stale/retained/
wrong-target receipts, device heartbeat trust/freshness, persisted audit/history,
restart uncertainty/no resend, actual healthy reconnect versus simulated recovery,
timeouts/rejection, admin/CSRF/revocation, existing job APIs, active assignment
visibility without leaking worker tokens, JavaScript escaping/logout races,
and host-compiled firmware validation.

## Commands

```bash
DL_NODE_BINARY=/usr/lib/chatgpt/resources/cua_node/bin/node \
  PYTHONDONTWRITEBYTECODE=1 .controller-venv/bin/python tools/run_tests.py --isolated \
  test_power_recovery.py test_student_portal.py test_admin_storage.py \
  test_recovery_portal.py test_staging_portal.py test_hybrid_portal_service.py

DL_NODE_BINARY=/usr/lib/chatgpt/resources/cua_node/bin/node \
  PYTHONDONTWRITEBYTECODE=1 .controller-venv/bin/python tools/run_tests.py --isolated \
  test_scheduler_policy.py test_scheduler_locality.py test_queue_controls.py \
  test_execution_ownership.py test_checkpoint_recovery.py test_sqlite_lock_safety.py \
  test_protected_service.py test_deployment_review.py \
  test_group_recovery.py test_distributed_dispatch.py
```

The two DDP files initially failed because the sandbox prohibited creating local
sockets. Both were rerun with localhost socket access and passed (7 cases each).
Tests use isolated source copies/disposable databases and never power hardware.
The final power/portal run after the assignment-display refinement passed 27 + 17
cases. Use your installed Node path elsewhere; a native C compiler is needed for
the firmware policy check.

An additional smoke check used the actual Paho 2.2.0 package installed only into
a temporary directory: callback API v2 construction, TLS context configuration,
MQTT v5 clean-session and message-expiry properties, non-retained QoS 0 dispatch
arguments. Network/client publishing was stubbed. This does not verify a real
broker, certificate provisioning, ACL enforcement, or ESP32 communication.

## Browser and hardware scope

The actual Flask/static app was opened in a browser using a disposable database,
temporary preview admin and mock mode. Verified login, dashboard preservation,
navigation expansion, recovery cards, blocked online-worker action, and the
shutdown warning/unchecked confirmation. Desktop (1280 px) and mobile (390 px)
layouts were checked for page overflow; screenshots were saved as review
artifacts. No request was sent through the visual preview. The preview used the
source checkout's legacy registry, so pi02/pi03 correctly appeared unreachable
at their legacy endpoints; that is not a diagnosis of their hybrid agents.
The preview server and temporary browser tab were closed afterward.

The firmware's shared C validation policy compiled with `cc -std=c11 -Wall
-Wextra -Werror` and passed replay/expiry/identity/clock/cooldown/pulse checks.
The ESP-IDF target toolchain is not installed in this environment, so the complete
ESP32 target build is **unverified**. Real TLS broker integration, target build,
flashing, GPIO10 voltage/driver compatibility, relay polarity, inactive reset/
brownout behavior, measured pulse duration, J2 wiring, and actual Pi recovery all
remain pending. Follow the [feature guide](remote-recovery.md) and
[firmware instructions](../firmware/esp32_power_controller/README.md) before
enabling MQTT mode. Software timer behavior does not certify electrical safety.

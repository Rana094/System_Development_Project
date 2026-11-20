# Remote Recovery

Remote Recovery extends the existing Flask portal. It defaults to **mock mode**
and does not require an ESP32, relay, MQTT package, or broker. Open the hamburger
menu, choose **Remote Recovery**, and sign in with an existing administrator
account. Main Dashboard remains the existing submission/monitoring screen;
Pi Dashboard Metrics is an explicitly empty Coming Soon page.

## Architecture and scope

The existing application uses Flask, static HTML/CSS/JavaScript, cookie sessions,
CSRF headers, `portal_admin`'s private operator-managed allowlist, and local SQLite.
`scheduler.load_nodes()` selects the process's actual worker registry, including
the protected `DL_NODES_CONFIG` inventory in the hybrid service. Agents expose
`/health` and `/resources`; the existing dashboard's three-second snapshot omits
heartbeat history, so recovery saves its own last successful real health probe.
This is a controller observation, not a hardware power sensor or push heartbeat.

| File | Responsibility |
|---|---|
| `controller/power_config.py` | Operator settings, bounds, node/device mapping |
| `controller/power_repository.py` | Additive migration, transactions, audit events |
| `controller/power_recovery.py` | Validation, worker probes, receipt processing, monitor |
| `controller/power_transport.py` | Isolated mock and optional TLS MQTT adapters |
| `controller/power_api.py` | Admin-only Flask API using existing middleware |
| `controller/portal_static/power.js`, `power.css` | Navigation, confirmation, cards, history |
| `firmware/esp32_power_controller/` | Independent ESP-IDF ESP32-S3 example |

Integration changes are confined to portal application construction, two small
session/navigation hooks, static markup, and inclusion of firmware in isolated
test copies. Training, dispatch, checkpoint, lease, and scheduling algorithms
are unchanged. The monitor only observes health; normal scheduling determines
when a recovered worker can run work. It never submits or restarts a training job.

The deployed pilot intentionally includes **pi02 and pi03**. Recovery will not
silently enroll pi01, merge inventories from another profile, or contact a worker
at an address supplied by a browser. To include pi01, enroll it using the existing
deployment/worker procedure, then add its power-device mapping. Do not run the
legacy scheduler against the pilot workers just to make all three cards appear.

## Start in mock mode

For an already prepared **source-checkout development installation**, use its
existing portal command with the following environment. Use a free port and
avoid running a second preparation/monitor owner against the same database:

```bash
export POWER_RECOVERY_MODE=mock
# Optional; otherwise a simulated device is derived for each registered worker:
export POWER_RECOVERY_CONFIG="$PWD/config/power-recovery.example.json"
.controller-venv/bin/python controller/student_portal.py --production --host 127.0.0.1 --port 8080
```

Use the existing account and admin grant mechanism. For the source-checkout
portal only (this command uses `storage/portal/`):

```bash
.controller-venv/bin/python controller/student_portal.py --grant-admin EXISTING_LOGIN
```

Do not reset passwords to start the feature. All power APIs are admin-only,
including status and history, since they include assigned jobs and operator
identities. Students retain their normal dashboard and see an access explanation
on Remote Recovery. Roles are checked from the private allowlist on every request;
changing a session field does not grant permission. The existing CLI also supports
`--revoke-admin`. Hybrid role changes must target that installation's configured
portal directory under its service identity, using the existing
`portal_admin.set_admin(directory, owner, enabled=True)` helper; the source-checkout
CLI does not grant roles to the pilot's separate account store.

Mock scenarios are configured per mapped device with `scenario`:

| Scenario | Simulated device behavior |
|---|---|
| `pulse` (default) | Reports a pulse; waits for genuine healthy agent recovery |
| `recover` | Ends as `SIMULATED_RECOVERY`; never marks the real worker healthy |
| `reject` | Reports rejection |
| `disconnected` | Request is blocked before dispatch |
| `ack_timeout` | No receipt; acknowledgement deadline expires |
| `worker_timeout` | Reports pulse; an offline worker reaches recovery timeout |

Real online and unknown workers remain blocked even in mock mode. Exercise all
mock branches through the isolated tests; do not shut down live Pis for UI tests.
Simulated ESP32 connectivity/heartbeats and pulse receipts are labeled throughout.
No mock scenario changes agent, scheduler, job, or checkpoint records. A real
agent becoming healthy can complete a mock request as `RECOVERED`, but the request
retains `mode=mock` / `simulated=true` and does not claim a physical pulse occurred.

## Safety and state machine

Physical power is always **Unknown** because this prototype has no independent
power-state sensor. An unreachable agent is not proof of shutdown. `ONLINE`
requires matching node identities and valid health/resources responses; partial,
malformed, wrong-identity, or uncertain responses become `UNKNOWN`, which blocks
the button. Both connection checks failing means `OFFLINE`, but still requires
an independent manual shutdown check. Any later sensor integration must add a
verified observation source rather than interpreting missed heartbeats.

An admin must independently check that the target is shut down and confirm one
100–500 ms button pulse (350 ms by default). A running Pi can interpret that
button as shutdown. Requests are bound to the displayed mock/MQTT mode so a stale
mock confirmation cannot activate real hardware after a deployment change.

```text
REQUESTED → VALIDATED → DISPATCHED → DEVICE_ACKNOWLEDGED
    → PULSE_REPORTED → WAITING_FOR_NODE → RECOVERED
                                    ↘ TIMED_OUT / FAILED
                                    ↘ SIMULATED_RECOVERY (mock only)
```

Publish success is only a dispatch attempt. A receipt must match the enrolled
node/device, current request, mode, boot ID, MQTT-session ID, and allowed timestamp
window. Duplicate/out-of-order receipts cannot regress state or create another
pulse. A real `RECOVERED` result requires subsequent valid `/health` **and**
`/resources` responses from that registered worker. Elapsed recovery time runs
from the controller receiving a pulse report to verifying the worker.

One active request per node is enforced both in SQLite and in the manager. The
default node cooldown is 60 seconds; each admin may submit at most five requests
per minute. Cooldown applies to failed attempts and persists across restarts.
There is no automatic retry or automatic power cycling. An ambiguous dispatch
or portal restart is recorded as failed with an uncertain hardware outcome;
already reported pulses can continue read-only recovery monitoring after restart.
Inspect the Pi independently before any later manual attempt.

## API

All endpoints require the existing authenticated administrator session. POSTs
also require the existing `X-CSRF-Token` and JSON content type.

| Method / route | Response |
|---|---|
| `GET /api/power/nodes` | Active registry, real agent state, separate device state, mode |
| `GET /api/power/nodes/<id>` | One node view |
| `POST /api/power/nodes/<id>/wake` | 202 plus persisted request lifecycle |
| `GET /api/power/requests/<id>` | Request, timestamps, audit events, outcome/duration |
| `GET /api/power/history?limit=20&offset=0` | Bounded pages, `items`, `has_more` |

POST JSON is exactly `{"confirmed_shutdown":true,"expected_mode":"mock"}`
(or `"mqtt"` after reviewing real mode). Topics, device IDs, duration, action,
requester, and worker addresses cannot be overridden from the browser. Missing
confirmation is 400, unauthenticated access 401, non-admin/CSRF rejection 403,
unknown objects 404, unsafe/conflicting state 409, and cooldown/rate limit 429.

## SQLite migration

Portal startup adds version 1 to `power_schema_versions` and creates
`power_devices`, `power_node_observations`, `power_recovery_requests`, and
`power_recovery_events`. These use the existing local job database path and
separate per-operation connections. No job/checkpoint table is replaced.
Indexed node/history queries and a partial unique index protect concurrent
active requests. Dispatch intent is committed durably **before** network I/O;
commands are never automatically replayed from database state. Timestamps are
UTC Unix seconds; MQTT uses explicit UTC ISO 8601 strings. Node/device identifiers
are reused, while historical requests survive registry removal. Each audit event
records the transition timestamp; the request retains the initiating login and
independent-shutdown confirmation source. No MQTT password or attempt token is
stored in the API history.

## Real MQTT configuration

Install the optional dependency in the portal's own environment:

```bash
.controller-venv/bin/python -m pip install -r config/power-mqtt-requirements.txt
```

Paho 2.x callback API v2 and MQTT v5 are used. Configure a private TLS Mosquitto
listener using `config/power-mosquitto.example.conf` and its ACL example. Generate
broker and individual device credentials outside this repository (for example,
use `mosquitto_passwd` interactively); never put passwords in command arguments,
the browser, or checked-in files. Provision a broker certificate matching its
DNS name and install the issuing CA on the controller and each ESP32.

Copy the JSON and environment examples to private operator-owned files, set
`POWER_RECOVERY_MODE=mqtt`, and define `POWER_MQTT_HOST`, `POWER_MQTT_PORT`,
`POWER_MQTT_CLIENT_ID`, `POWER_MQTT_USERNAME`, `POWER_MQTT_PASSWORD`, and
`POWER_MQTT_CA`. Real mode fails closed without host, credentials, and CA.
Example device mapping is explicit:

| Worker | Device / MQTT username | Command topic |
|---|---|---|
| pi01 | esp32-pi01 | cluster/power/pi01/cmd |
| pi02 | esp32-pi02 | cluster/power/pi02/cmd |
| pi03 | esp32-pi03 | cluster/power/pi03/cmd |

Each also has `/ack`, `/heartbeat`, and `/availability`. Device credentials can
read only that device's command topic and publish only its own telemetry. The
controller publishes commands and reads telemetry. Extra future workers require
their own credentials/ACL entry and mapping, not a new frontend.

Both clients use clean sessions. Commands are QoS 0, non-retained, and carry an
MQTT v5 message expiry plus `issued_at` / `expires_at` in the payload. Choosing
QoS 0 deliberately accepts command loss to avoid automatic command redelivery;
failure requires operator inspection, never an automatic retry. The Paho adapter
does not publish when disconnected. Devices reject retained, expired, duplicate,
wrong-target, old-boot/session, invalid-duration, cooldown, or clock-untrusted
commands. The firmware publishes a fresh session ID on reconnect, and persistent
NVS deduplication is committed before relay activation.

Availability alone never enables power commands. The controller requires a fresh,
non-retained, increasing-timestamp, clock-synced device heartbeat (default 30 s
freshness). The Last Will can only mark a device disconnected. Controller broker
disconnect/reconnect clears device availability until another fresh heartbeat.
Keep controller/ESP32 clocks synchronized. The example firmware fails closed
before NTP sync or after its clock-sync trust window expires. This prototype
assumes a trusted LAN/time source; production deployments should provision and
assess a suitably trusted time service as well as broker security.

The Pis do **not** need their own MQTT clients: the independently powered ESP32s
connect to the broker. Use the existing VPN/website login for remote access;
do not expose ESP32 management or an unauthenticated broker on the Internet.

## Ubuntu deployment and rollback

For this laptop's existing `pilot-20261111-074d980811f0` portal, the helper
`tools/deploy_remote_recovery_portal.py` stages a separate release from the
installed source plus the ten portal feature files. It never uses the existing
passwordless drain/activate privileges to bypass deployment authentication.

```bash
python3 -I -B tools/deploy_remote_recovery_portal.py
# Use the exact --apply command printed by staging; sudo asks in your terminal.
```

The installer checks source hashes and the active base release, refuses active
training/queued work or preparation, preserves the original installed release,
backs up SQLite, rehearses the additive migration on a copy, and changes only
the portal service through `60-remote-recovery-mock.conf`. It forces mock mode
and clears optional power configuration. Startup/static/session verification
must pass; failure removes that override and restarts the original portal
without replacing job data. Five disposable installer checks cover source
tampering, unsafe inputs, idle checks, privilege checks, success and rollback.
Installing requires the operator's normal sudo authentication; staging does not.

After successful installation, sign in at the same `:8081` website and open the
hamburger menu. To deliberately roll back later, first ensure portal preparation
is idle, remove only `/etc/systemd/system/dl-hybrid-portal.service.d/60-remote-recovery-mock.conf`,
then run `sudo systemctl daemon-reload` and
`sudo systemctl restart dl-hybrid-portal.service`. Additive tables and recovery
audit history remain. Do not restore the backup over newer jobs.

For a source-checkout user service, use `systemctl --user edit dl-student-portal`
to add `[Service]` / `EnvironmentFile=/absolute/private/power.env`, then run
`systemctl --user daemon-reload` and restart **that portal only** after checking
that portal preparation is idle. Preserve the existing state and account store.
Default mock mode requires no dependency installation. Leave the dispatcher and
worker services alone.

The installed hybrid pilot runs an immutable reviewed release under `/opt/`,
with separate state under `/var/lib/`. Editing this checkout or restarting the
pilot does not install these new files. Follow the repository's reviewed release,
backup, idle migration rehearsal, and deployment process; include all new
controller/static files and the optional Paho dependency only if enabling MQTT.
Use a system-service drop-in for `dl-hybrid-portal.service`, readable private
settings under the `ml-publisher` service identity, and reviewed broker network
access. Restart the updated portal after preparation is idle. Do not overwrite
the old release, reset its accounts, change its enrolled worker scope, or start
the legacy controller alongside it. See the existing
[pilot deployment procedure](storage/64-v8-pilot-deployment.md).

Before rollout, back up local SQLite using the existing backup procedure and
rehearse additive startup on a copy. Verify session login, admin-only status,
history, mock behavior, existing submissions, and worker overview. This feature
does not require changing agent/checkpoint versions. Rollback switches back to
the prior portal release/configuration while retaining additive power tables and
audit data. Never restore an old database over new job history to remove this UI.

## Verification and troubleshooting

```bash
# Set DL_NODE_BINARY to your actual Node executable if node is not on PATH.
DL_NODE_BINARY=/usr/lib/chatgpt/resources/cua_node/bin/node \
  PYTHONDONTWRITEBYTECODE=1 .controller-venv/bin/python tools/run_tests.py --isolated \
  test_power_recovery.py test_student_portal.py test_admin_storage.py \
  test_recovery_portal.py test_staging_portal.py test_hybrid_portal_service.py
```

The power suite uses disposable SQLite, deterministic clocks, test transports,
the actual Flask/JavaScript APIs, and host-compiled firmware validation policy.
It needs a C compiler for the native firmware-policy test and Node for the DOM
harness. It does not contact workers, alter live state, or activate hardware.
The browser harness checks interactions and escaping; real browser layout is a
separate visual check. Firmware target compilation and physical acceptance are
separate from the host policy test; see the firmware README.
Recorded software results and explicit unverified hardware scope are in the
[verification report](remote-recovery-verification.md).

- No menu: refresh after deploying both static files and backend changes, then sign in.
- 403: confirm the active installation's private admin allowlist and CSRF token.
- Worker offline in the old portal but online elsewhere: verify profile/address/port;
  legacy agents use 5000, the current pilot uses private-LAN 5001.
- ESP32 Unknown/Disconnected: check mapping, TLS/ACL, broker connection, clock sync,
  non-retained heartbeats, and freshness. A retained online message is insufficient.
- Failed/timeout: inspect the Pi and device logs. Dispatch/ack/pulse are different
  milestones. Do not repeat a physical pulse without checking actual shutdown.
- Menu visible but APIs 404: static assets were updated without restarting the
  portal process that loads the new routes, or the wrong release was deployed.

## Physical acceptance (pending real hardware)

Use the firmware README's build/provisioning and electrical checklist. Verify
GPIO10 input compatibility, relay polarity, inactive bias across boot/reset and
loss of ESP32 power, pulse length, isolation, and J2 dry-contact wiring with the
Pi disconnected first. Then test the complete chain on an independently verified
shut-down Pi, observe receipt and real agent recovery, and test disconnect, replay,
expiry, reset, clock loss, and stuck-network behavior. Verify that an online Pi's
button remains blocked. No target firmware flash, relay activation, or physical
boot/reset/voltage acceptance is claimed by the software tests.

Primary implementation references: [Paho Python client](https://eclipse.dev/paho/files/paho.mqtt.python/html/client.html),
[ESP-IDF 5.5.6 MQTT](https://docs.espressif.com/projects/esp-idf/en/v5.5.6/esp32s3/api-reference/protocols/mqtt.html),
[Raspberry Pi power button/J2](https://github.com/raspberrypi/documentation/blob/master/documentation/asciidoc/computers/raspberry-pi/power-button.adoc).

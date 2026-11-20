# ESP32-S3 power-button controller example

Target: ESP32-S3-N16R8, ESP-IDF **5.5.x**, GPIO10. This is independent firmware;
the website defaults to mock mode and never needs this device to run. Target
toolchain compilation, flashing, and electrical/relay testing remain hardware
acceptance work. The shared validation policy is separately host-compiled and
tested by `tests/test_power_recovery.py`.

## Configure and build

Install the official [ESP-IDF toolchain](https://docs.espressif.com/projects/esp-idf/en/v5.5.6/esp32s3/get-started/index.html)
and source its `export.sh`. From this folder:

```bash
cp main/config.example.h main/config.h
# Edit config.h with this device's private Wi-Fi/MQTT settings and node mapping.
# Copy your broker's issuing CA PEM to broker_ca.pem (verify hostname/certificate).
idf.py set-target esp32s3
idf.py build
idf.py -p /dev/ttyACM0 flash monitor
```

Local configuration, CA, build outputs and SDK settings are ignored. Do not
commit passwords. Default flash size is 16 MB; this firmware does not require
PSRAM, so no 8 MB PSRAM mode is assumed. Verify board/USB/flash settings for your
actual N16R8 carrier in `idf.py menuconfig`. Use the MQTT v5 setting from
`sdkconfig.defaults`; ESP-IDF 5.5 supplies the MQTT component. Do not substitute
an unreviewed library/protocol version without compiling and testing it.

Provision each board with its own MQTT password and node identity:

| POWER_DEVICE_ID / MQTT username | POWER_NODE_ID |
|---|---|
| esp32-pi01 | pi01 |
| esp32-pi02 | pi02 |
| esp32-pi03 | pi03 |

Apply the matching per-device ACL from `config/power-mosquitto.example.acl`.
Only enroll workers actually present in the active controller registry. The
ESP32 uses Wi-Fi/TLS to reach MQTT independently of the Pi; power it separately
so it stays operational while the Pi is shut down. The Pi needs an adequate
connected supply: a J2 button press cannot restore missing supply power.

## Protocol and fail-closed behavior

The controller publishes to `cluster/power/<node>/cmd` at QoS 0 without retain.
The board subscribes with a clean MQTT v5 session, and sends non-retained
`heartbeat`, `availability` Last Will, and `ack` telemetry. Every heartbeat
includes node/device identity, clock synchronization, UTC timestamp, a random
boot ID, and a newly generated MQTT-session ID. Availability alone is not enough
to enable the website button. The Last Will only removes connectivity.

Commands must match both identities and the current boot/session, contain a
valid UUID, action `power_button_pulse`, 100–500 ms duration, credible issue/expiry
timestamps (maximum 15 s lifetime), and pass the 60 s device cooldown. Boot also
has a 60 s lockout. The node must have completed NTP sync recently; no trustworthy
clock means no pulse. Do not expose NTP to an untrusted network for deployment.

Deduplication is committed to NVS before any activation. The persisted most recent
UUID, boot/session nonce, short TTL, and longer cooldown jointly reject replay
without writing a growing flash log. NVS initialization/write failure fails closed;
firmware does not erase the deduplication store automatically. A duplicate or
invalid command is rejected, never replayed after reconnect or reset.

The MQTT callback places validated-size messages on a bounded queue and never
activates the relay. Retained and fragmented/oversized messages are rejected.
The command task persists deduplication, reports `accepted`, rechecks expiry,
then starts a bounded timer. The timer drives the relay inactive independently
of MQTT and reports completion back to the task, which sends `pulse_executed`.
Network disconnect immediately releases GPIO, stops the outstanding operation,
and never triggers a new one. A lost receipt can leave the controller uncertain;
inspect the Pi before any later request. There is no physical contact sensor,
so `pulse_executed` is a firmware GPIO/timer report, not proof the contacts closed.

## Electrical and physical verification

Raspberry Pi's [J2 documentation](https://github.com/raspberrypi/documentation/blob/master/documentation/asciidoc/computers/raspberry-pi/power-button.adoc)
describes a normally open momentary contact across the two pads. Use only the
relay's isolated **COM/NO dry contacts** across J2. Do not put the relay's 5 V
coil supply or ESP32 GPIO voltage onto J2. Confirm the actual Pi board supports
the described power-button interface before connecting it.

A **5 V coil rating does not establish 3.3 V input compatibility**. Verify module
input thresholds, current, isolation/ground arrangement, active-high/low behavior,
and the required transistor/level driver. GPIO10 is a 3.3 V logic signal, not a
relay-coil power source. Select the appropriate `POWER_RELAY_ACTIVE_LEVEL` only
after testing the electrical interface.

Software sets the inactive output latch before enabling the pin and uses a timer
to release it. During reset/boot ROM the pin can be high impedance: **software
cannot guarantee reset safety**. Use an appropriate external inactive pull and
driver (and, where required, a hardware pulse limiter). Verify startup, reset,
brownout, loss of ESP32 supply, and firmware stall behavior with a meter/scope
and disconnected Pi before attaching J2. Firmware timer scheduling is not a
hardware guarantee against every stall or a failed relay contact.

Physical acceptance must check inactive startup/reset, one bounded pulse,
disconnect while pulsing, broker restart, duplicate/retained/expired packets,
clock-loss rejection, independent ESP32 supply, real Pi boot, and subsequent
healthy `/health` plus `/resources` responses. Never test this by pulsing a Pi
that is running training. No physical verification is implied by a host test.

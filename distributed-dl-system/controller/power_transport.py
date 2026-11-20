"""Power transports: no delivery retries, retained commands, or offline queue."""
from datetime import datetime, timezone
import json
import logging
import os
import threading
import time


def utc(value):
    return datetime.fromtimestamp(value, timezone.utc).isoformat().replace('+00:00', 'Z')


def epoch(value):
    if not isinstance(value, str) or len(value) > 40 or not value.endswith('Z'):
        raise ValueError('UTC timestamp required')
    return datetime.fromisoformat(value.replace('Z', '+00:00')).timestamp()


class MockPowerTransport:
    simulated = True

    def __init__(self, settings, clock=time.time):
        self.settings, self.clock = settings, clock
        self.pending, self.sent = [], []
        self.lock = threading.Lock()
        self.connected = True

    def start(self, receive, disconnected):
        self.receive = receive

    def publish(self, node_id, command):
        with self.lock:
            self.sent.append(dict(command))
            scenario = self.settings.device(node_id).get('scenario', 'pulse')
            if scenario == 'disconnected':
                raise ConnectionError('Mock device disconnected')
            if scenario != 'ack_timeout':
                self.pending.append((self.clock() + self.settings.mock_delay, node_id, dict(command), scenario))

    def tick(self):
        with self.lock:
            now = self.clock()
            due = [p for p in self.pending if p[0] <= now]
            self.pending[:] = [p for p in self.pending if p[0] > now]
        for _, node, command, scenario in due:
            data = dict(request_id=command['request_id'], node_id=node,
                        device_id=self.settings.device(node)['device_id'],
                        boot_id='mock-boot', session_id='mock-session', timestamp=utc(now),
                        status='rejected' if scenario == 'reject' else 'pulse_executed')
            self.receive(node, 'ack', data, False)

    def close(self):
        self.connected = False


class MQTTTransport:
    simulated = False

    def __init__(self, settings):
        # Optional dependency: default mock startup does not import paho.
        import paho.mqtt.client as mqtt
        from paho.mqtt.properties import Properties
        from paho.mqtt.packettypes import PacketTypes
        self.mqtt, self.Properties, self.PacketTypes = mqtt, Properties, PacketTypes
        self.settings = settings
        self.host = os.environ.get('POWER_MQTT_HOST', '')
        self.port = int(os.environ.get('POWER_MQTT_PORT', '8883'))
        username, password = os.environ.get('POWER_MQTT_USERNAME'), os.environ.get('POWER_MQTT_PASSWORD')
        if not self.host or not username or not password or not os.environ.get('POWER_MQTT_CA'):
            raise ValueError('MQTT requires host, credentials, and trusted TLS CA configuration')
        self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2,
                                  client_id=os.environ.get('POWER_MQTT_CLIENT_ID', 'dl-power-controller'),
                                  protocol=mqtt.MQTTv5)
        self.client.username_pw_set(username, password)
        self.client.tls_set(ca_certs=os.environ['POWER_MQTT_CA'])
        self.client.reconnect_delay_set(1, 10)
        self.client.connect_timeout = 5
        self.connected = False
        self.topics = {}
        for node, device in settings.devices.items():
            if device.get('enabled', True):
                for kind in ('ack', 'heartbeat', 'availability'):
                    self.topics[f'cluster/power/{node}/{kind}'] = (node, kind)

    def start(self, receive, disconnected):
        self.receive, self.disconnected = receive, disconnected
        def on_connect(client, userdata, flags, reason, properties):
            self.connected = reason == 0
            # Require a new, non-retained heartbeat after every connection.
            disconnected()
            if self.connected:
                for topic in self.topics:
                    client.subscribe(topic, qos=0)
        def on_disconnect(client, userdata, flags, reason, properties):
            self.connected = False
            disconnected()
        def on_message(client, userdata, message):
            if message.topic not in self.topics or message.retain or len(message.payload) > 2048:
                return
            try:
                data = json.loads(message.payload)
                receive(*self.topics[message.topic], data, bool(message.retain))
            except (ValueError, TypeError, KeyError):
                return
            except Exception:
                logging.getLogger(__name__).exception('Power telemetry could not be recorded; no commands retried')
        self.client.on_connect, self.client.on_disconnect, self.client.on_message = on_connect, on_disconnect, on_message
        properties = self.Properties(self.PacketTypes.CONNECT)
        properties.SessionExpiryInterval = 0
        self.client.connect_async(self.host, self.port, keepalive=15, clean_start=True, properties=properties)
        self.client.loop_start()

    def publish(self, node_id, command):
        device = self.settings.devices.get(node_id)
        if (not device or not device.get('enabled', True) or command.get('node_id') != node_id
                or command.get('device_id') != device['device_id']):
            raise ValueError('Unregistered power device')
        if epoch(command['expires_at']) <= time.time():
            raise ValueError('Power command expired before dispatch')
        if not self.connected or not self.client.is_connected():
            raise ConnectionError('MQTT broker disconnected; command not queued')
        properties = self.Properties(self.PacketTypes.PUBLISH)
        properties.MessageExpiryInterval = self.settings.command_ttl
        # QoS 0 intentionally sacrifices delivery for no client resend after reconnect.
        info = self.client.publish(f'cluster/power/{node_id}/cmd', json.dumps(command),
                                   qos=0, retain=False, properties=properties)
        if info.rc != self.mqtt.MQTT_ERR_SUCCESS:
            raise ConnectionError('MQTT command dispatch failed; do not retry automatically')

    def tick(self):
        pass

    def close(self):
        self.connected = False
        self.client.disconnect()
        self.client.loop_stop()

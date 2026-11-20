"""Operator-owned configuration. Mock mode never imports or constructs MQTT."""
from dataclasses import dataclass, field
import json
import os
from pathlib import Path
import re

IDENTIFIER = re.compile(r'^[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}$')
SCENARIOS = {'pulse', 'recover', 'reject', 'disconnected', 'ack_timeout', 'worker_timeout'}


@dataclass(frozen=True)
class PowerSettings:
    mode: str = 'mock'
    pulse_ms: int = 350
    command_ttl: int = 10
    ack_timeout: int = 15
    recovery_timeout: int = 120
    cooldown: int = 60
    heartbeat_ttl: int = 30
    devices: dict = field(default_factory=dict)
    mock_delay: float = 1

    def __post_init__(self):
        if self.mode not in ('mock', 'mqtt'):
            raise ValueError('POWER_RECOVERY_MODE must be mock or mqtt')
        for name, low, high in (('pulse_ms', 100, 500), ('command_ttl', 3, 15),
                               ('ack_timeout', 3, 60), ('recovery_timeout', 10, 1800),
                               ('cooldown', 10, 3600), ('heartbeat_ttl', 5, 60)):
            value = getattr(self, name)
            if type(value) is not int or not low <= value <= high:
                raise ValueError('Invalid power setting: ' + name)
        if not 0 <= self.mock_delay <= 10:
            raise ValueError('Invalid mock delay')
        seen = set()
        for node, device in self.devices.items():
            if not IDENTIFIER.fullmatch(node) or not isinstance(device, dict):
                raise ValueError('Invalid power device mapping')
            if set(device) - {'device_id', 'enabled', 'scenario'}:
                raise ValueError('Unknown power device setting')
            device_id = device.get('device_id', '')
            if not IDENTIFIER.fullmatch(device_id) or device_id in seen:
                raise ValueError('Unique power device IDs required')
            seen.add(device_id)
            if type(device.get('enabled', True)) is not bool:
                raise ValueError('Device enabled must be boolean')
            if device.get('scenario', 'pulse') not in SCENARIOS:
                raise ValueError('Unknown mock scenario')

    def device(self, node_id):
        if not IDENTIFIER.fullmatch(node_id):
            raise ValueError('Unsafe node ID for MQTT topics')
        if node_id in self.devices:
            return dict(self.devices[node_id])
        if self.mode == 'mock':
            return dict(device_id='mock-' + node_id, enabled=True, scenario='pulse')
        return None


def load_settings():
    path = os.environ.get('POWER_RECOVERY_CONFIG')
    data = json.loads(Path(path).read_text()) if path else {}
    if not isinstance(data, dict):
        raise ValueError('Power configuration must be an object')
    data['mode'] = os.environ.get('POWER_RECOVERY_MODE', data.get('mode', 'mock'))
    return PowerSettings(**data)

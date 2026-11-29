"""Local configuration; importing this module does not read the original project."""
from dataclasses import dataclass,field
import ipaddress
import os
from pathlib import Path

from dotenv import dotenv_values
from .live_config import LiveConfig,load_live
from .application.config import ApplicationConfig,load_application

PROJECT_ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Settings:
    mode: str
    bind: str
    port: int
    database: Path
    live: LiveConfig=field(default_factory=LiveConfig,repr=False)
    application: ApplicationConfig=field(default_factory=ApplicationConfig,repr=False)


def load_settings(overrides=None):
    values = {**dotenv_values(PROJECT_ROOT / '.env'), **os.environ, **(overrides or {})}
    mode = values.get('MONITORING_MODE', 'demo')
    if mode not in ('demo', 'live', 'hybrid'):
        raise ValueError('MONITORING_MODE must be demo, live or hybrid')
    bind = values.get('MONITORING_BIND', '127.0.0.1')
    try:
        loopback = bind == 'localhost' or ipaddress.ip_address(bind).is_loopback
    except ValueError:
        loopback = False
    if not loopback:
        raise ValueError('MONITORING_BIND must be a loopback address')
    raw_port = str(values.get('MONITORING_PORT', '8091'))
    if not raw_port.isascii() or not raw_port.isdigit() or not 1 <= int(raw_port) <= 65535:
        raise ValueError('MONITORING_PORT must be an integer from 1 to 65535')
    raw_path = Path(values.get('MONITORING_DATABASE') or f'var/{mode}/monitoring.sqlite3')
    database = (PROJECT_ROOT / raw_path).resolve()
    if not database.is_relative_to(PROJECT_ROOT) or database == PROJECT_ROOT:
        raise ValueError('MONITORING_DATABASE must stay inside monitoring-lab')
    if database.suffix not in ('.db', '.sqlite3'):
        raise ValueError('MONITORING_DATABASE must name a .db or .sqlite3 file')
    live=load_live(values,PROJECT_ROOT,mode)
    application=load_application(values,PROJECT_ROOT,mode)
    infrastructure={live.admin_token,live.student_token,*(node.sidecar_token for node in live.nodes)}-{''}
    if any(grant.token in infrastructure for grant in application.grants):
        raise ValueError('Application owner tokens must be separate from infrastructure tokens')
    if application.enabled and database.is_relative_to(application.root):
        raise ValueError('Monitoring database must be separate from published application sources')
    return Settings(mode, bind, int(raw_port), database,live,application)

"""Explicit owner grants and local snapshot publication; disabled by default."""
from dataclasses import dataclass,field
from datetime import datetime
from pathlib import Path
import re
from ..live_config import token
from .sources import strict_json,SourceUnavailable


def owner_id(value):
    return isinstance(value,str) and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.@-]{0,127}',value) is not None


@dataclass(frozen=True)
class OwnerGrant:
    owner:str
    token:str=field(repr=False)
    expires_at:float


@dataclass(frozen=True)
class ApplicationConfig:
    enabled:bool=False
    root:Path|None=None
    publication:str='publication.json'
    max_age_seconds:int=30
    grants:tuple=field(default=(),repr=False)


def load_application(values,root,mode):
    if mode=='demo' or not values.get('MONITORING_APPLICATION_SOURCES'):return ApplicationConfig()
    path=(root/Path(values['MONITORING_APPLICATION_SOURCES'])).resolve()
    if not path.is_relative_to(root) or not path.is_file() or path.stat().st_size>16384:raise ValueError('Application profile must be <=16KiB inside monitoring-lab')
    try:data=strict_json(path.read_bytes())
    except SourceUnavailable:raise ValueError('Invalid application profile JSON') from None
    if type(data) is not dict or set(data)-{'schema_version','enabled','root','publication','max_age_seconds','authorization','grants'} or type(data.get('schema_version')) is not int or data.get('schema_version')!=1 or type(data.get('enabled')) is not bool:raise ValueError('Unsupported application profile')
    if not data['enabled']:return ApplicationConfig()
    if data.get('authorization')!='operator-provisioned-owner-grants':raise ValueError('Trusted operator owner-grant provisioning is required')
    source=(root/Path(data.get('root','var/application-sources'))).resolve()
    if source==root/'var' or not source.is_relative_to(root/'var'):raise ValueError('Application snapshot root must be under monitoring-lab/var')
    publication=data.get('publication','publication.json')
    if not isinstance(publication,str) or not re.fullmatch(r'[A-Za-z0-9_.-]{1,80}\.json',publication):raise ValueError('Use a fixed publication JSON filename')
    age=data.get('max_age_seconds',30)
    if type(age) is not int or not 5<=age<=300:raise ValueError('Application freshness must be5–300seconds')
    rows=data.get('grants')
    if not isinstance(rows,list) or not 1<=len(rows)<=64:raise ValueError('Provision1–64expiring owner grants')
    grants=[]
    for row in rows:
        if type(row) is not dict or set(row)!={'owner','token_env','expires_at'} or not owner_id(row['owner']):raise ValueError('Invalid owner grant')
        env=row['token_env']
        if not isinstance(env,str) or not re.fullmatch(r'[A-Z][A-Z0-9_]{1,79}',env):raise ValueError('Use a token environment variable')
        secret=token(values.get(env))
        try:
            date=datetime.fromisoformat(row['expires_at'].replace('Z','+00:00'))
            if date.tzinfo is None:raise ValueError
            expires=date.timestamp()
        except (ValueError,TypeError,AttributeError,OverflowError):raise ValueError('Grant expires_at needs a timezone timestamp') from None
        if secret in [g.token for g in grants]:raise ValueError('Owner tokens must be unique')
        grants.append(OwnerGrant(row['owner'],secret,expires))
    return ApplicationConfig(True,source,publication,age,tuple(grants))

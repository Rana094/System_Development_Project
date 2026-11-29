"""Operator-only allowlist. Never infer URLs or tokens from browser requests."""
from dataclasses import dataclass,field
import ipaddress
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

NODES=('pi01','pi02','pi03')


def token(value):
    if not isinstance(value,str) or not 32<=len(value)<=256 or not value.isascii() or any(not 33<=ord(c)<=126 for c in value):raise ValueError('Live tokens need32–256visible ASCII characters without whitespace')
    return value


def endpoint(value):
    if value is None:return None
    if not isinstance(value,str) or len(value)>256:raise ValueError('Invalid source URL')
    parsed=urlsplit(value)
    try:
        address=ipaddress.ip_address(parsed.hostname)
        port=parsed.port
    except (ValueError,TypeError):raise ValueError('Source URLs require a literal IP address and valid port') from None
    if parsed.scheme not in ('http','https') or parsed.username is not None or parsed.password is not None or parsed.query or parsed.fragment or parsed.path not in ('','/') or address.is_unspecified or address.is_multicast or port is not None and not 1<=port<=65535:
        raise ValueError('Source URLs must be http(s) literal-IP base origins without credentials/path/query/fragment')
    return value.rstrip('/')


@dataclass(frozen=True)
class NodeSource:
    id:str
    agent_url:str|None=None
    read_resources:bool=False
    sidecar_url:str|None=None
    sidecar_token:str=field(default='',repr=False)
    interface:str|None=None


@dataclass(frozen=True)
class LiveConfig:
    nodes:tuple=()
    interval_seconds:int=10
    timeout_seconds:float=2
    stale_after_seconds:int=30
    servers:dict=field(default_factory=dict)
    admin_token:str=field(default='',repr=False)
    student_token:str=field(default='',repr=False)


def load_live(values,root,mode):
    # Demo ignores even malformed live configuration and never reads its file/secrets.
    if mode=='demo':return LiveConfig()
    name=values.get('MONITORING_SOURCES')
    if not name:return LiveConfig()
    path=(root/Path(name)).resolve()
    if not path.is_relative_to(root) or not path.is_file() or path.stat().st_size>16384:raise ValueError('Sources file must be <=16KiB inside monitoring-lab')
    def unique(pairs):
        result={}
        for key,value in pairs:
            if key in result:raise ValueError('Duplicate source config field')
            result[key]=value
        return result
    data=json.loads(path.read_text(),object_pairs_hook=unique)
    keys={'schema_version','nodes','interval_seconds','timeout_seconds','stale_after_seconds','servers','admin_token_env','student_token_env'}
    if type(data) is not dict or set(data)-keys or type(data.get('schema_version')) is not int or data['schema_version']!=1:raise ValueError('Unsupported source configuration')
    def secret(key,required=False):
        env=data.get(key)
        if env is None:
            if required:raise ValueError('An admin_token_env is required for configured live sources')
            return ''
        if not isinstance(env,str) or not re.fullmatch(r'[A-Z][A-Z0-9_]{1,79}',env):raise ValueError('Use an environment variable name for tokens')
        return token(values.get(env))
    admin=secret('admin_token_env',True);student=secret('student_token_env')
    if student and student==admin:raise ValueError('Admin and student tokens must differ')
    interval=data.get('interval_seconds',10);timeout=data.get('timeout_seconds',2);stale=data.get('stale_after_seconds',30)
    if type(interval) is not int or not 5<=interval<=60 or type(timeout) not in (int,float) or not .1<=timeout<=3 or type(stale) is not int or not interval*2<=stale<=300:raise ValueError('Invalid polling/freshness bounds')
    rows=data.get('nodes',[])
    if not isinstance(rows,list) or len(rows)>3:raise ValueError('Configure at most pi01/pi02/pi03')
    nodes=[]
    for row in rows:
        if type(row) is not dict or set(row)-{'id','agent_url','read_resources','sidecar_url','sidecar_token_env','interface'} or row.get('id') not in NODES or row.get('id') in [n.id for n in nodes]:raise ValueError('Invalid/duplicate node configuration')
        agent=endpoint(row.get('agent_url'));sidecar=endpoint(row.get('sidecar_url'));read=row.get('read_resources',False);interface=row.get('interface')
        if type(read) is not bool or read and not agent:raise ValueError('read_resources requires configured agent')
        if interface is not None and (not isinstance(interface,str) or not re.fullmatch(r'[A-Za-z0-9_.:-]{1,40}',interface)):raise ValueError('Invalid interface')
        env=row.get('sidecar_token_env');side_token=''
        if sidecar:
            if not isinstance(env,str) or not re.fullmatch(r'[A-Z][A-Z0-9_]{1,79}',env):raise ValueError('sidecar_token_env required')
            side_token=token(values.get(env))
        nodes.append(NodeSource(row['id'],agent,read,sidecar,side_token,interface))
    urls=[url for node in nodes for url in (node.agent_url,node.sidecar_url) if url]
    if len(urls)!=len(set(urls)):raise ValueError('Source origins must be unique to avoid identity ambiguity')
    servers=data.get('servers',{})
    if type(servers) is not dict or len(servers)>16 or any(not isinstance(k,str) or not isinstance(v,str) or not 1<=len(k)<=256 or not 1<=len(v)<=80 for k,v in servers.items()):raise ValueError('Invalid server aliases')
    return LiveConfig(tuple(nodes),interval,float(timeout),stale,servers,admin,student)

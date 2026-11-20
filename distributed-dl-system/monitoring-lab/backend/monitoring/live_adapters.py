"""Validated projections only. No legacy imports, jobs, leases or private payload passthrough."""
from dataclasses import replace
import math
import re
from .nfs_schema import NfsMount,NfsSample,COUNTER_UNITS
from .nfs_counters import derive_window
from .live_transport import SourceError,get_json

UNITS={'node.cpu.utilization':'percent','node.cpu.logical_cores':'cores','node.memory.total':'bytes','node.memory.used':'bytes',
       'node.memory.available':'bytes','node.memory.utilization':'percent','node.swap.total':'bytes','node.swap.used':'bytes','node.swap.utilization':'percent',
       'node.disk.root.total':'bytes','node.disk.root.free':'bytes','node.disk.root.utilization':'percent','node.temperature':'Celsius',
       'node.uptime':'seconds','node.network.rx_rate':'bits/second','node.network.tx_rate':'bits/second'}


def number(value,low=0,high=2**53-1):
    if value is None:return None
    if type(value) not in (float,int) or not math.isfinite(value) or not low<=value<=high:raise SourceError('invalid_numeric_metric')
    return value


def obj(value):
    if value is None:return {}
    if type(value) is not dict:raise SourceError('invalid_object_schema')
    return value


def metric(name,value,source,at,*,quality=()):
    return dict(name=name,value=value,unit=UNITS.get(name,'percent'),origin='actual',source_id=source,sample_at=at,
                status='fresh' if value is not None else 'unavailable',quality_flags=list(quality) or (['not_exported_or_unavailable'] if value is None else []),calculation='derived' if name.endswith('_rate') else 'observed')


class AgentAdapter:
    def __init__(self,source,transport=get_json):self.source=source;self.transport=transport
    def health(self,timeout=2):
        data=self.transport(self.source.agent_url,'/health',timeout=timeout)
        if data.get('node')!=self.source.id or data.get('status')!='ONLINE':raise SourceError('agent_identity_or_health_mismatch')
        return {'reachable':True,'source_id':'agent:'+self.source.id,'origin':'actual','observed_at':None}
    def resources(self,timeout=2):
        data=self.transport(self.source.agent_url,'/resources',timeout=timeout)
        if data.get('node')!=self.source.id or data.get('status')!='ONLINE':raise SourceError('agent_identity_or_health_mismatch')
        at=number(data.get('timestamp'),0,253402300799)
        if at is None:raise SourceError('capture_time_missing')
        source='agent:'+self.source.id;cpu=obj(data.get('cpu'));memory=obj(data.get('memory'));disk=obj(data.get('disk'))
        values={'node.cpu.utilization':number(cpu.get('usage_percent'),0,100),'node.cpu.logical_cores':number(cpu.get('logical_cores'),1,1024),
                'node.memory.utilization':number(memory.get('usage_percent'),0,100),'node.disk.root.utilization':number(disk.get('usage_percent'),0,100),
                'node.temperature':number(data.get('temperature_c'),-40,150)}
        for target,items,key in (('node.memory.total',memory,'total_gb'),('node.memory.used',memory,'used_gb'),('node.memory.available',memory,'available_gb'),('node.disk.root.total',disk,'total_gb'),('node.disk.root.free',disk,'free_gb')):
            raw=number(items.get(key),0,1e6);values[target]=round(raw*1024**3) if raw is not None else None
        metrics={name:metric(name,values.get(name),source,at,quality=['rounded_gib_approximation'] if name.endswith(('.total','.used','.available','.free')) else ['legacy_shared_network_window_unknown'] if name.startswith('node.network.') else ()) for name in UNITS}
        return dict(observed_at=at,metrics=metrics,per_core=[],network=[],nfs=[],nfs_catalog_status='unsupported',note='Legacy network rates omitted; GET resources updates shared sampler. No job/allocation fields retained.')


def validate_mount(row,node,at,mono):
    if type(row) is not dict or row.get('schema_version')!=1 or row.get('origin')!='actual' or row.get('source_id')!='sidecar:'+node or row.get('observed_at')!=at or row.get('monotonic_seconds')!=mono:raise SourceError('nfs_sample_identity_mismatch')
    try:
        mount=NfsMount(**row['mount'])
        if mount.worker_id!=node:raise ValueError
        raw=row['counters']
        if type(raw) is not dict or set(raw)!=set(COUNTER_UNITS):raise ValueError
        values={}
        for key,value in raw.items():
            if value is None:values[key]=None;continue
            if type(value) is not str or not value.isascii() or not value.isdigit() or len(value)>20:raise ValueError
            values[key]=int(value)
        return NfsSample(mount,at,row['counter_epoch'],row['state'],values,origin='actual',source_id='sidecar:'+node)
    except (ValueError,TypeError,KeyError):raise SourceError('invalid_nfs_schema') from None


class SidecarAdapter:
    def __init__(self,source,transport=get_json):self.source=source;self.transport=transport
    def snapshot(self,timeout=2):
        data=self.transport(self.source.sidecar_url,'/v1/snapshot',token=self.source.sidecar_token,timeout=timeout)
        if data.get('node_id')!=self.source.id or data.get('schema_version')!=1 or data.get('origin')!='actual' or data.get('source_id')!='sidecar:'+self.source.id:raise SourceError('sidecar_identity_or_schema_mismatch')
        at=number(data.get('observed_at'),0,253402300799);mono=number(data.get('monotonic_seconds'))
        if at is None or mono is None:raise SourceError('capture_time_missing')
        cpu=obj(data.get('cpu'));mem=obj(data.get('memory'));disk=obj(data.get('disk'));source='sidecar:'+self.source.id
        values={'node.cpu.utilization':number(cpu.get('usage_percent'),0,100),'node.cpu.logical_cores':number(cpu.get('logical_cores'),1,1024),
                'node.memory.total':number(mem.get('total_bytes')),'node.memory.used':number(mem.get('used_bytes')),'node.memory.available':number(mem.get('available_bytes')),
                'node.memory.utilization':number(mem.get('usage_percent'),0,100),'node.swap.total':number(mem.get('swap_total_bytes')),'node.swap.used':number(mem.get('swap_used_bytes')),
                'node.swap.utilization':number(mem.get('swap_usage_percent'),0,100),'node.disk.root.total':number(disk.get('total_bytes')),'node.disk.root.free':number(disk.get('free_bytes')),
                'node.disk.root.utilization':number(disk.get('usage_percent'),0,100),'node.temperature':number(data.get('temperature_c'),-40,150),'node.uptime':number(data.get('uptime_seconds'))}
        raw_net=data.get('network');raw_core=cpu.get('per_core');raw_mounts=data.get('nfs')
        if not isinstance(raw_net,list) or len(raw_net)>64 or not isinstance(raw_core,list) or len(raw_core)>1024 or not isinstance(raw_mounts,list) or len(raw_mounts)>32:raise SourceError('source_catalog_limit_or_schema')
        network=[]
        for row in raw_net:
            name=row.get('interface') if isinstance(row,dict) else None
            if not isinstance(name,str) or not re.fullmatch(r'[A-Za-z0-9_.:-]{1,40}',name) or name in [n['interface'] for n in network]:raise SourceError('invalid_interface_identity')
            network.append(dict(interface=name,rx_bits_per_second=number(row.get('rx_bits_per_second')),tx_bits_per_second=number(row.get('tx_bits_per_second'))))
        chosen=next((row for row in network if row['interface']==self.source.interface),{})
        values['node.network.rx_rate']=chosen.get('rx_bits_per_second');values['node.network.tx_rate']=chosen.get('tx_bits_per_second')
        metrics={name:metric(name,value,source,at,quality=['nic_wide_not_nfs',*(['configured_interface_missing_or_unset'] if not chosen else [])] if name.startswith('node.network.') else ()) for name,value in values.items()}
        per_core=[]
        for row in raw_core:
            name=row.get('core') if isinstance(row,dict) else None
            if not isinstance(name,str) or not re.fullmatch(r'cpu[0-9]{1,4}',name) or name in [r['core'] for r in per_core]:raise SourceError('invalid_core_identity')
            per_core.append(dict(core=name,usage_percent=number(row.get('usage_percent'),0,100)))
        mounts=[validate_mount(row,self.source.id,at,mono) for row in raw_mounts]
        if len({row.mount.mount_id for row in mounts})!=len(mounts):raise SourceError('duplicate_mount_identity')
        status=data.get('nfs_catalog_status')
        if status not in ('available','unavailable'):raise SourceError('invalid_mount_catalog_status')
        heartbeat=obj(data.get('heartbeat'))
        if heartbeat.get('sampled_at')!=at or heartbeat.get('status') not in ('ok','degraded'):raise SourceError('invalid_collector_heartbeat')
        return dict(observed_at=at,monotonic_seconds=mono,metrics=metrics,per_core=per_core,network=network,nfs=mounts,nfs_catalog_status=status,
                    heartbeat_status=heartbeat['status'],note='Actual Linux observations; mounted metadata does not prove working NFS I/O. No NIC totals inferred.')


def live_window(previous,current,previous_mono,current_mono,max_gap):
    # Physical sample timestamps remain on the API. Only elapsed calculation uses
    # the remote monotonic clock, protected by per-mount boot/process epochs.
    old=replace(previous,observed_at=previous_mono) if previous is not None else None
    return derive_window(old,replace(current,observed_at=current_mono),max_gap_seconds=max_gap)


class LiveNfsCollector:
    """NfsCollector protocol adapter; requested_at never backdates actual capture."""
    def __init__(self,source,transport=get_json):self.adapter=SidecarAdapter(source,transport)
    def sample(self,requested_at):return tuple(self.adapter.snapshot()['nfs'])

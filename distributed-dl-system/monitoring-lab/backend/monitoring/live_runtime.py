"""Explicitly started, bounded read-only polling; API readers never trigger I/O."""
from collections import defaultdict,deque
from concurrent.futures import ThreadPoolExecutor
import copy
import threading
import time
from .live_adapters import AgentAdapter,SidecarAdapter,UNITS,live_window
from .live_transport import SourceError,get_json
from .live_config import NODES
from .nfs_schema import METRICS


class LiveRuntime:
    def __init__(self,config,transport=get_json,clock=time.time,monotonic=time.monotonic):
        self.config=config;self.transport=transport;self.clock=clock;self.monotonic=monotonic
        self.lock=threading.RLock();self.poll_lock=threading.Lock();self.stop_event=threading.Event();self.thread=None
        self.states={};self.histories=defaultdict(lambda:deque(maxlen=120));self.mounts={};self.mount_baselines={}
        self.sources={node.id:node for node in config.nodes}
    @property
    def enabled(self):return any(n.agent_url or n.sidecar_url for n in self.config.nodes)
    def start(self):
        if not self.enabled or self.thread is not None:return
        self.thread=threading.Thread(target=self.run,name='monitoring-live-poller',daemon=True);self.thread.start()
    def close(self):
        self.stop_event.set()
        if self.thread:self.thread.join(timeout=3)
    def run(self):
        while not self.stop_event.is_set():
            self.poll_once();self.stop_event.wait(1)
    def poll_once(self):
        if not self.poll_lock.acquire(blocking=False):return False
        try:
            with self.lock:
                now=self.monotonic()
                def due(node):
                    kinds=([ 'agent_health' ] if node.agent_url else [])+(['agent_resources'] if node.read_resources else [])+(['sidecar'] if node.sidecar_url else [])
                    return any(now>=self.states.get((node.id,kind),{}).get('next_poll',0) for kind in kinds)
                ready=[node for node in self.config.nodes if due(node)]
            if ready:
                with ThreadPoolExecutor(max_workers=3,thread_name_prefix='monitoring-read') as pool:list(pool.map(self.poll_node,ready))
            return True
        finally:self.poll_lock.release()
    def poll_node(self,node):
        agent=AgentAdapter(node,self.transport);sidecar=SidecarAdapter(node,self.transport)
        operations=[]
        if node.agent_url:
            operations.append(('agent_health',lambda:agent.health(timeout=self.config.timeout_seconds)))
            if node.read_resources:operations.append(('agent_resources',lambda:agent.resources(self.config.timeout_seconds)))
        if node.sidecar_url:operations.append(('sidecar',lambda:sidecar.snapshot(self.config.timeout_seconds)))
        for kind,operation in operations:
            key=(node.id,kind);mono=self.monotonic()
            with self.lock:
                state=self.states.setdefault(key,dict(data=None,error=None,failures=0,next_poll=0,last_attempt=None,last_success=None,sample_received_mono=None,initial_age=0))
                if mono<state['next_poll']:continue
                state['last_attempt']=self.clock()
            try:
                data=operation();at=self.clock();captured=data.get('observed_at')
                if captured is not None and (at-captured>self.config.stale_after_seconds or captured-at>5):raise SourceError('stale_sample_or_clock_skew')
                with self.lock:
                    old=state['data'];old_at=old.get('observed_at') if old else None
                    if captured is not None and old_at is not None and captured<old_at:raise SourceError('sample_time_went_backwards')
                    is_new=captured is None or captured!=old_at
                    if is_new:
                        if kind=='sidecar':self.update_nfs(node,data)
                        self.record_metrics(node.id,kind,data)
                        state.update(data=data,last_success=at,sample_received_mono=self.monotonic(),initial_age=max(0,at-captured) if captured is not None else 0)
                    state.update(error=None,failures=0,next_poll=self.monotonic()+self.config.interval_seconds)
            except Exception as error:
                with self.lock:
                    state['failures']+=1;state['error']=str(error) if isinstance(error,SourceError) else 'unsupported_source_schema'
                    state['next_poll']=self.monotonic()+min(60,self.config.interval_seconds*2**min(5,state['failures']-1))
                    self.record_gap(node.id,kind,state['last_attempt'])
    def record_metrics(self,node,kind,data):
        for name,item in data.get('metrics',{}).items():
            self.histories[(node,kind,'',name)].append(copy.deepcopy(item))
    def record_gap(self,node,kind,at):
        for key,history in list(self.histories.items()):
            if key[0:2]==(node,kind) and history:
                history.append(dict(history[-1],value=None,status='unavailable',sample_at=at,quality_flags=['source_poll_failed']))
    def update_nfs(self,node,data):
        if data['nfs_catalog_status']!='available':
            for (worker,mount_id),row in list(self.mounts.items()):
                if worker==node.id:
                    row['catalog_status']='unavailable';row['state']='unknown'
                    for name,item in row['metrics'].items():
                        item.update(value=None,status='unavailable',quality_flags=['mount_catalog_unavailable'],sample_at=data['observed_at'])
                        self.histories[(node.id,'sidecar',mount_id,name)].append(copy.deepcopy(item))
            return
        current_ids=set()
        for sample in data['nfs']:
            identity=(node.id,sample.mount.mount_id);current_ids.add(identity)
            previous,previous_mono=self.mount_baselines.get(identity,(None,None))
            window=live_window(previous,sample,previous_mono,data['monotonic_seconds'],min(120,self.config.interval_seconds*3))
            # Conservative baseline: namespace/boot/remount/source epoch and monotonic
            # identity guard all cumulative deltas. Never use local request intervals.
            metrics={name:dict(name=name,value=window.values[name],unit=METRICS[name][0],origin='actual',source_id=sample.source_id,
                              sample_at=sample.observed_at,status='fresh' if window.values[name] is not None else 'unavailable',
                              calculation='derived',window_seconds=window.elapsed,quality_flags=window.flags[name]) for name in METRICS}
            row=dict(sample.document(),metrics=metrics,catalog_status='available',io_health='not_probed',
                     server_label=self.config.servers.get(sample.mount.server_id,sample.mount.server_id),last_observed_at=sample.observed_at,
                     note='Client mount scope; possible shared-superblock counters are never totaled. NIC traffic is separate.')
            self.mounts[identity]=row;self.mount_baselines[identity]=(sample,data['monotonic_seconds'])
            for name,item in metrics.items():self.histories[(node.id,'sidecar',sample.mount.mount_id,name)].append(copy.deepcopy(item))
        for identity,row in list(self.mounts.items()):
            if identity[0]!=node.id or identity in current_ids:continue
            row.update(state='not_observed',catalog_status='available',observed_at=data['observed_at'])
            for name,item in row['metrics'].items():
                item.update(value=None,status='unavailable',quality_flags=['mount_not_observed'],sample_at=data['observed_at'])
                self.histories[(node.id,'sidecar',identity[1],name)].append(copy.deepcopy(item))
            self.mount_baselines.pop(identity,None)
        # Prevent unbounded state across frequent mounts/namespace changes. Latest256
        # rows retained; historical keys whose entity disappeared are evicted too.
        own=[key for key in self.mounts if key[0]==node.id]
        for key in sorted(own,key=lambda k:self.mounts[k]['last_observed_at'],reverse=True)[32:]:
            del self.mounts[key];self.mount_baselines.pop(key,None)
            for hist in [k for k in self.histories if k[0]==node.id and k[2]==key[1]]:del self.histories[hist]
    def source_status(self,node,kind):
        state=self.states.get((node,kind))
        if state is None:return dict(status='not_sampled',age_seconds=None,last_attempt=None,last_success=None,error=None,consecutive_failures=0)
        age=None if state['sample_received_mono'] is None else max(0,self.monotonic()-state['sample_received_mono'])+state['initial_age']
        status='unavailable' if state['data'] is None else 'stale' if state['error'] or age is not None and age>self.config.stale_after_seconds else 'fresh'
        return dict(status=status,age_seconds=age,last_attempt=state['last_attempt'],last_success=state['last_success'],
                    error=state['error'],consecutive_failures=state['failures'],next_poll_in_seconds=max(0,state['next_poll']-self.monotonic()))
    def node(self,node_id):
        with self.lock:
            node=self.sources.get(node_id);kind='sidecar' if node and node.sidecar_url else 'agent_resources'
            status=self.source_status(node_id,kind);data=(self.states.get((node_id,kind)) or {}).get('data')
            sources={name:self.source_status(node_id,name) for name in ('agent_health','agent_resources','sidecar') if (node_id,name) in self.states}
            if not node:sources={}
            metrics=copy.deepcopy(data.get('metrics',{})) if data else {}
            for item in metrics.values():
                if item['value'] is not None and status['status']!='fresh':item.update(status='stale',quality_flags=[*item['quality_flags'],'source_stale'])
            mounts=copy.deepcopy([row for key,row in self.mounts.items() if key[0]==node_id])
            for row in mounts:
                if status['status']!='fresh':
                    for item in row['metrics'].values():
                        if item['value'] is not None:item['status']='stale';item['quality_flags']=[*item['quality_flags'],'source_stale']
            return dict(id=node_id,configured=bool(node and (node.agent_url or node.sidecar_url)),origin='actual',
                        reachable=any(s['status']=='fresh' for s in sources.values()),electrical_power_state='unknown',primary_source=kind,
                        status=status['status'] if node and (node.agent_url or node.sidecar_url) else 'not_configured',sources=sources,metrics=metrics,
                        per_core=copy.deepcopy(data.get('per_core',[])) if data else [],network=copy.deepcopy(data.get('network',[])) if data else [],
                        nfs=mounts,nfs_catalog_status=data.get('nfs_catalog_status','unavailable') if data else 'unavailable',
                        collector_heartbeat=data.get('heartbeat_status') if data else None,
                        note='Configured sidecar is primary when present; no silent fallback to agent/demo metrics. Per-core/NIC rows share primary source freshness.')
    def overview(self):
        with self.lock:
            nodes=[self.node(node) for node in NODES]
            fresh=[row for row in nodes if row['status']=='fresh']
            def average(name):
                values=[row['metrics'][name]['value'] for row in fresh if name in row['metrics'] and row['metrics'][name]['value'] is not None]
                return dict(value=sum(values)/len(values) if values else None,unit='percent',covered_nodes=len(values),configured_nodes=sum(row['configured'] for row in nodes),basis='Unweighted mean of fresh node percentages; not capacity-weighted')
            return dict(origin='actual',snapshot_at=self.clock(),configured_workers=sum(row['configured'] for row in nodes),reachable_workers=sum(row['reachable'] for row in nodes),
                        primary_fresh_workers=len(fresh),cpu=average('node.cpu.utilization'),ram=average('node.memory.utilization'),
                        polling_enabled=self.enabled,poller_running=self.thread is not None and self.thread.is_alive(),interval_seconds=self.config.interval_seconds,
                        history_retention='Latest120 points per source/entity/metric, in memory; resets on restart',live_verification='operator_verification_required')
    def history(self,node,metric_name,mount_id='',limit=120):
        with self.lock:
            source=self.sources.get(node);kind='sidecar' if source and source.sidecar_url else 'agent_resources'
            return dict(origin='actual',node_id=node,mount_id=mount_id or None,name=metric_name,items=copy.deepcopy(list(self.histories.get((node,kind,mount_id,metric_name),()))[-limit:]),
                        retention='bounded_process_memory',note='Captured source values with explicit failure gaps; no interpolation, demo fallback or restart backfill.')

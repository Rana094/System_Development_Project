import type { History, Metric } from '../dashboard/types';

export const nfsScenarios = {healthy:'Healthy mounts',slow_server:'Slow NFS server',
  retransmission_spike:'NFS retransmission spike',unavailable_mount:'Unavailable mount',
  missing_rpc:'Missing RPC metrics',counter_reset:'Counter reset / remount'} as const;
export type Scenario = keyof typeof nfsScenarios;
export const nfsMetrics = {
  'nfs.read.payload_rate': {label:'Read throughput',unit:'bytes/second',legend:'NFS READ payload'},
  'nfs.write.payload_rate': {label:'Write throughput',unit:'bytes/second',legend:'NFS WRITE payload'},
  'nfs.rpc.operations_rate': {label:'RPC operations',unit:'operations/second',legend:'Completed RPC operations'},
  'nfs.rpc.rtt': {label:'RPC round-trip time',unit:'seconds',legend:'Observation-weighted mean'},
  'nfs.rpc.retransmissions_rate': {label:'Retransmission rate',unit:'retransmissions/second',legend:'Extra RPC transmissions'},
  'nfs.rpc.retransmission_ratio': {label:'Retry fraction',unit:'percent',legend:'Extra / all transmissions'},
} as const;
export type NfsMetric = Metric & {dimensions:{mount_ids:string[];covered_mounts:number;selected_mounts:number};reset_id:string|null;window_seconds:number};
export type MountIdentity = {mount_id:string;worker_id:string;server_id:string;export:string;mount_point:string;namespace_id:string;access:'ro'|'rw';filesystem:string};
export type NfsMount = MountIdentity & {role:'client';state:'mounted'|'unavailable';health:string;observed_at:string;
  counter_epoch:string;origin:'simulated';counters:Record<string,string|null>;metrics:Record<string,NfsMetric>};
export type NfsServer = {id:string;name:string;role:'server';status:'not_measured';server_metrics_available:false;
  exports:{path:string;access:string}[];note:string};
export type NfsSnapshot = {schema_version:1;origin:'simulated';source_id:'demo-nfs-v1';snapshot_at:string;scenario:Scenario;
  mount_catalog:MountIdentity[];mounts:NfsMount[];server:NfsServer;window_seconds:number;
  summary:{health:string;configured_mounts:number;selected_mounts:number;mounted:number;unavailable:number;
    missing_rpc_mounts:number;metrics:Record<string,NfsMetric>};
  worker_comparison:{worker_id:string;role:'client';selected_mounts:number;metrics:Record<string,NfsMetric>}[];
  topology:{server:NfsServer;clients:{id:string;role:'client'}[];edges:{mount_id:string;client_id:string;server_id:string;export:string;access:string;state:string;health:string}[]}};
export type NfsHistory = {schema_version:1;origin:'simulated';source_id:'demo-nfs-v1';role:'client';
  snapshot_at:string;mount_ids:string[];series:History[]};

export function nfsChartSeries(history:NfsHistory,name:keyof typeof nfsMetrics):History[] {
  if (history.schema_version!==1 || history.origin!=='simulated' || history.role!=='client' || history.source_id!=='demo-nfs-v1')
    throw new Error('Unsupported NFS history source.');
  const series=history.series.find(item=>item.name===name);
  if (!series || series.items.some(item=>item.unit!==nfsMetrics[name].unit || item.origin!=='simulated'
      || item.source.id!=='demo-nfs-v1' || !['mount','nfs_selection'].includes(item.scope)
      || (item.value!==null && !Number.isFinite(item.value)) || !Number.isFinite(Date.parse(item.sample_at||''))))
    throw new Error('Invalid NFS metric history.');
  return [series];
}

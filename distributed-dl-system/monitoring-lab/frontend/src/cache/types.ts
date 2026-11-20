export const cacheScenarios={distribution:'502 MB distribution',verified_chunks:'Verified chunk coverage',missing_metadata:'Missing metadata',eviction:'Cache eviction',registry_unavailable:'Cache registry unavailable',stale_inventory:'Stale inventory'} as const;
export type CacheScenario=keyof typeof cacheScenarios;
export type FileCoverage={path:string;paths:string[];sha256:string|null;size_bytes:number|null;cached_bytes:number|null;proven_lower_bound_bytes:number;complete:boolean|null;coverage_state:string;proof:string;verified_ranges:number[][];quality_flags:string[]};
export type WorkerCoverage={worker_id:string;inventory_status:string;required_bytes:number|null;cached_bytes:number|null;proven_lower_bound_bytes:number;coverage_percent:number|null;complete:boolean|null;coverage_state:string;unique_objects:number;complete_objects:number;local_bytes:number|null;remote_required_bytes:number|null;transfer_savings_estimate_bytes:number|null;estimate_basis:string;files?:FileCoverage[]};
export type Dataset={id:string;name:string;version:string;manifest_sha256:string;manifest_complete:boolean;origin:'simulated';layer:'application_cache';source_id:'demo-cache-v1';observed_at:string;required_bytes:number|null;logical_file_paths:number;unique_objects:number;cached_workers:string[];partial_workers:string[];unknown_workers:string[];workers:WorkerCoverage[]};
export type WorkerUsage={worker_id:string;inventory_status:string;observed_at:string;cache_id:string;epoch:string;sequence:number;logical_verified_bytes:number|null;proven_lower_bound_bytes:number;capacity_bytes:number|null;utilization_percent:number|null;physical_allocated_bytes:null;disk_total_bytes:number|null;disk_used_bytes:number|null;lookup_hits:number|null;lookup_misses:number|null;hit_ratio_percent:number|null;lookup_scope:string;over_capacity:boolean|null};
export type FsWorker={worker_id:string;status:string;read_operations_total:number|null;write_operations_total:number|null;objects_culled_total:number|null;backing_used_bytes:number|null;lookup_hits:number|null;lookup_misses:number|null;hit_ratio_percent:number|null;counter_epoch:string|null;observed_at:string;reason:string};
export type CacheSnapshot={schema_version:1;origin:'simulated';snapshot_at:string;scenario:CacheScenario;
  application:{layer:'application_cache';label:string;source_id:'demo-cache-v1';origin:'simulated';registry_status:'available'|'unavailable';observed_at:string|null;reason?:string;datasets:Dataset[];workers:WorkerUsage[];evictions:{id:string;worker_id:string;object_sha256:string;bytes_removed:number;observed_at:string;reason:string;layer:string}[];usage_basis:string;estimate_basis:string};
  fscache:{layer:'linux_fscache';label:string;source_id:'demo-fscache-v1';origin:'simulated';snapshot_at:string;scope:string;schema_profile:string;workers:FsWorker[];note:string};
  nfs:{layer:'nfs_storage';label:string;route:'/nfs';note:string};cross_layer_total_bytes:null;cross_layer_savings_bytes:null;warnings:string[]};
export type CacheDetail={schema_version:1;origin:'simulated';source_id:'demo-cache-v1';snapshot_at:string;scenario:CacheScenario;dataset:Dataset};
export const cacheBytes=(value:number|null|undefined)=>value==null||!Number.isFinite(value)?'—':(value/1_000_000).toFixed(2)+' MB';
export const cachePercent=(value:number|null)=>value===null?'—':value.toFixed(2)+'%';
export const cacheCount=(value:number|null)=>value===null?'Unavailable':String(value);
export function assertCacheDataset(dataset:Dataset):void {
  if(dataset.layer!=='application_cache'||dataset.source_id!=='demo-cache-v1'||dataset.origin!=='simulated'
    ||dataset.workers.some(row=>[row.cached_bytes,row.required_bytes,row.coverage_percent].some(value=>value!==null&&!Number.isFinite(value))))throw new Error('Unsupported dataset evidence or provenance.');
}
export function assertCacheSnapshot(data:CacheSnapshot):void {
  if(data.schema_version!==1||data.origin!=='simulated'||data.application?.source_id!=='demo-cache-v1'||data.application.layer!=='application_cache'
    ||data.fscache?.source_id!=='demo-fscache-v1'||data.fscache.layer!=='linux_fscache'||data.fscache.origin!=='simulated'
    ||data.application.origin!=='simulated'||!['available','unavailable'].includes(data.application.registry_status)
    ||data.cross_layer_total_bytes!==null||data.cross_layer_savings_bytes!==null||!Number.isFinite(Date.parse(data.snapshot_at)))throw new Error('Unsupported cache provenance or layer totals.');
  for(const dataset of data.application.datasets)assertCacheDataset(dataset);
}

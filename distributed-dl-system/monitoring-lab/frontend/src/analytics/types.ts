import type { History,Metric } from '../dashboard/types';
export const analyticsScenarios={standard:'Single-worker and DDP training',missing_training_metrics:'Missing training instrumentation',missing_scheduler_information:'Missing scheduler information',job_source_unavailable:'Job source unavailable',scheduler_source_unavailable:'Scheduler source unavailable'} as const;
export type AnalyticsScenario=keyof typeof analyticsScenarios;
export const trainingMetrics={'job.training.step':{label:'Global step',unit:'steps'},'job.training.epoch':{label:'Completed epochs',unit:'epochs'},'job.loss':{label:'Training loss',unit:'dimensionless'},'job.accuracy':{label:'Validation accuracy',unit:'percent'},'job.training.samples_rate':{label:'Training throughput',unit:'samples/second'}} as const;
export type JobSummary={id:string;name:string;owner:string;status:string;display_phase:string;execution:'single'|'ddp';world_size:number;workers:string[];allocation_state:string;current_attempt:number|null;target_steps:number;target_epochs:number;global_step:number|null;completed_epochs:number|null;progress_percent:number|null;queued_at:string;origin:'simulated';source_id:'demo-jobs-v1';observed_at:string|null;snapshot_at:string};
export type Attempt={number:number;world_size:number;status:string;started_at:string;finished_at:string|null;ranks:{rank:number;worker_id:string;instrumented:boolean}[]};
export type Checkpoint={id:string;attempt:number;global_step:number;state:'candidate'|'committed';world_size:number;acknowledged_ranks:number[];size_bytes:number|null;observed_at:string;recoverable_group:boolean;note:string};
export type Recovery={items:{id:string;attempt:number;kind:string;observed_at:string;message:string;checkpoint_id:string|null}[];status:string;fault_to_detection_seconds:null;fault_to_detection_reason:string;detection_to_restore_seconds:number|null;resume_latency_seconds:number|null;note:string};
export type JobDetail=JobSummary&{attempts:Attempt[];latest_metrics:Record<string,Metric>;metric_scope_note:string;synchronization_metrics:{name:string;unit:string;value:null;reason:string}[];checkpoints:Checkpoint[];recovery:Recovery};
export type JobsList={schema_version:1;origin:'simulated';source_id:'demo-jobs-v1';snapshot_at:string;scenario:AnalyticsScenario;items:JobSummary[];status_counts:Record<string,number>;total_visible:number;filtered_count:number;scope:string};
export type DetailResponse={schema_version:1;origin:'simulated';source_id:'demo-jobs-v1';snapshot_at:string;scenario:AnalyticsScenario;job:JobDetail};
export type TrainingHistory={schema_version:1;origin:'simulated';source_id:'demo-jobs-v1';snapshot_at:string;scenario:AnalyticsScenario;job_id:string;attempt:number;rank:number|null;world_size:number;scope_note:string;series:History[]};
export type LogResponse={schema_version:1;origin:'simulated';source_id:'demo-jobs-v1';snapshot_at:string;scenario:AnalyticsScenario;job_id:string;attempt:number|null;rank:number|null;truncated:boolean;items:{id:string;job_id:string;attempt:number;rank:number;worker_id:string;observed_at:string;level:string;message:string}[]};
export type Candidate={worker_id:string;eligible:boolean|null;available_cores:number|null;available_memory_bytes:number|null;cpu_percent:number|null;cached_bytes:number|null;required_bytes:number|null;remote_bytes_estimate:number|null;cache_evidence:string;recorded_reasons:string[]|null;cache_layer:string};
export type Decision={id:string;job_id:string;attempt:number|null;observed_at:string;requested_workers:number;requested_cores_per_worker:number|null;requested_memory_bytes_per_worker:number|null;policy:string|null;candidates:Candidate[]|null;selected_workers:string[]|null;recorded_reasons:string[]|null;trace_status:string;selected_remote_bytes_estimate:number|null;transfer_estimate_basis:string;note:string;evidence:'synthetic_recorded_trace';origin:'simulated';source_id:'demo-scheduler-v1'};
export type DecisionList={schema_version:1;origin:'simulated';source_id:'demo-scheduler-v1';scenario:AnalyticsScenario;snapshot_at:string;items:Decision[];job_ids:string[];filtered_count:number};
export type DecisionDetail={schema_version:1;origin:'simulated';source_id:'demo-scheduler-v1';scenario:AnalyticsScenario;snapshot_at:string;decision:Decision};
export function assertAnalytics(data:{schema_version:number;origin:string;source_id:string;snapshot_at:string},source='demo-jobs-v1'){
  if(data.schema_version!==1||data.origin!=='simulated'||data.source_id!==source||!Number.isFinite(Date.parse(data.snapshot_at)))throw new Error('Unsupported analytics provenance.');
}
export function trainingSeries(data:TrainingHistory,name:keyof typeof trainingMetrics):History[]{
  assertAnalytics(data);const series=data.series.find(item=>item.name===name);
  if(!series||series.items.some(item=>{
    const dimensions=(item as Metric&{dimensions:{job_id:string;attempt:number;rank:number|null}}).dimensions;
    return item.origin!=='simulated'||item.source.id!=='demo-jobs-v1'||item.unit!==trainingMetrics[name].unit||dimensions?.job_id!==data.job_id||dimensions?.attempt!==data.attempt||dimensions?.rank!==data.rank||item.scope!==(data.rank===null?'job':'rank')||(item.value!==null&&!Number.isFinite(item.value))||!Number.isFinite(Date.parse(item.sample_at||''));
  }))throw new Error('Training history scope or units differ.');
  return [series];
}

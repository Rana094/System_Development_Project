export type Clock={simulated_at:number|null;steps:number};
export type RecoveryNode={node_id:string;connectivity:string;agent_health:string;esp32_status:string|null;simulated_power_state:string;observed_at:number;electrical_power_state:'unknown';actual_esp32_connection_available:false;note:string};
export type RecoveryEvent={id:number;action_id:string|null;node_id:string;job_id:string|null;kind:string;simulated_at:number;message:string;details:Record<string,unknown>;origin:'simulated'};
export type Attempt={id:number;action_id:string;node_id:string;job_id:string;from_worker:string;to_worker:string;checkpoint_step:number;status:string;simulated_at:number};
export type RecoveryData={schema_version:1;origin:'simulated';source_id:'demo-recovery-v1';clock:Clock;nodes:RecoveryNode[];events:RecoveryEvent[];attempts:Attempt[];migrations:{job_id:string;from_worker:string;to_worker:string;checkpoint_step:number;simulated_at:number;action_id:string}[];controls:{demo_only:true;simulated_actions_enabled:boolean;live_power_controls:false;external_command_transport:false;actions:ActionName[]};limits:{events:number;attempts:number};counts:{events:number;attempts:number};note:string};
export const actionLabels={simulate_power_on:'SIMULATED power on',simulate_power_off:'SIMULATED power off',simulate_recovery:'SIMULATED recovery'} as const;
export type ActionName=keyof typeof actionLabels;
export type ActionIntent={node_id:string;action:ActionName;request_id:string;expected_mode:'demo'};
export type ActionResult={request_id:string;node_id:string;action:ActionName;status:string;origin:'simulated';simulated_at:number;external_command_sent:false;electrical_power_state:'unknown'};
export type Rule={id:string;metric:string;label:string;unit:string;kind:'numeric'|'boolean';warning:number;critical:number;hysteresis:number;duration_seconds:number;resolve_seconds:number;enabled:boolean;revision:number;updated_at:number};
export type RuleValues=Pick<Rule,'revision'|'warning'|'critical'|'hysteresis'|'duration_seconds'|'resolve_seconds'|'enabled'>;
export type RuleCatalog={schema_version:1;origin:'simulated';items:Rule[];evaluation_mode:'explicit_simulation_clock';live_sources_available:false;scenarios:Record<string,string>;step_seconds:number;max_steps:number;entities:string[];clock:Clock};
export type Alert={id:number;rule_id:string;label:string;unit:string;entity_id:string;source_id:string;origin:'simulated';severity:'warning'|'critical';status:'active'|'resolved';started_at:number;opened_at:number;last_seen_at:number;last_value:number;sample_count:number;resolved_at:number|null;resolution_reason:string|null;acknowledged_at:number|null;acknowledged_by:string|null;data_status:string;last_sample_at:number|null;latest_value:number|null};
export type Pending={rule_id:string;entity_id:string;source_id:string;origin:'simulated';pending_target:string;pending_since:number;last_sample_at:number;label:string;required_seconds:number};
export type AlertsData={schema_version:1;origin:'simulated';items:Alert[];filtered_count:number;counts:{active:number;resolved:number;unacknowledged:number};pending:Pending[];clock:Clock;notifications:string};
export type AlertEvent={id:number;alert_id:number;kind:string;observed_at:number;actor:string|null;details:Record<string,unknown>;rule_id:string;entity_id:string;source_id:string;origin:'simulated'};
export type AlertHistory={schema_version:1;origin:'simulated';items:AlertEvent[];clock:Clock};
export function assertSimulated(value:{origin?:string;schema_version?:number}){if(value?.schema_version!==1||value.origin!=='simulated')throw new Error('Expected a version1 SIMULATED operations response. No actual-source fallback is allowed.');}
export function timeLabel(value:number|null|undefined){return value!=null&&value>0?new Date(value*1000).toISOString().replace('.000Z','Z'):'Not observed';}
export function label(value:string){return value.replaceAll('_',' ');}

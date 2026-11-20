import { useEffect,useState } from 'react';
import { requestJson } from '../api';
import { useDemoSession } from '../dashboard/DemoSession';
import { assertAnalytics,trainingMetrics,trainingSeries,type AnalyticsScenario,type DecisionDetail,type DecisionList,type DetailResponse,type JobsList,type LogResponse,type TrainingHistory } from './types';
export function useJobs(scenario:AnalyticsScenario,status:string,execution:string,worker:string,jobId:string|undefined,attempt:string,rank:string,level:string){
  const {principal}=useDemoSession();const [revision,setRevision]=useState(0);
  const [state,setState]=useState<{loading:boolean;error?:string;list?:JobsList;detail?:DetailResponse;history?:TrainingHistory;logs?:LogResponse;attempt:number|null}>({loading:true,attempt:null});
  useEffect(()=>{
    if(!principal)return;let active=true;const controller=new AbortController();const timer=window.setTimeout(()=>controller.abort(),5000);setState({loading:true,attempt:null});
    async function load(){
      const query=new URLSearchParams({scenario});
      if(!jobId){
        if(status)query.set('status',status);if(execution)query.set('execution',execution);if(worker)query.set('worker_id',worker);
        const list=await requestJson<JobsList>('/jobs?'+query,controller.signal);assertAnalytics(list);
        if(active)setState({loading:false,list,attempt:null});return;
      }
      const path='/jobs/'+encodeURIComponent(jobId);
      const detail=await requestJson<DetailResponse>(path+'?'+query,controller.signal);assertAnalytics(detail);
      if(detail.job.id!==jobId||detail.job.origin!=='simulated'||detail.job.source_id!=='demo-jobs-v1')throw new Error('Job detail identity differs.');
      const selected=attempt?Number(attempt):detail.job.current_attempt;
      query.set('at',detail.snapshot_at);
      if(selected!==null)query.set('attempt',String(selected));if(rank)query.set('rank',rank);
      let history:TrainingHistory|undefined;
      if(selected!==null){
        history=await requestJson<TrainingHistory>(path+'/history?'+query,controller.signal);
        if(history.job_id!==jobId||history.attempt!==selected||history.rank!==(rank?Number(rank):null)||history.snapshot_at!==detail.snapshot_at||history.scenario!==scenario)throw new Error('Training snapshot and scope differ.');
        for(const name of Object.keys(trainingMetrics)as(keyof typeof trainingMetrics)[])trainingSeries(history,name);
      }
      if(level)query.set('level',level);
      const logs=await requestJson<LogResponse>(path+'/logs?'+query,controller.signal);assertAnalytics(logs);
      if(logs.job_id!==jobId||logs.snapshot_at!==detail.snapshot_at||logs.attempt!==selected||logs.rank!==(rank?Number(rank):null)||logs.scenario!==scenario)throw new Error('Training log scope differs.');
      if(active)setState({loading:false,detail,history,logs,attempt:selected});
    }
    void load().catch(error=>{if(active)setState({loading:false,attempt:null,error:controller.signal.aborted?'Job analytics request timed out.':error.message});}).finally(()=>window.clearTimeout(timer));
    return()=>{active=false;controller.abort();window.clearTimeout(timer);};
  },[scenario,status,execution,worker,jobId,attempt,rank,level,revision,principal?.id]);
  return {...state,refresh:()=>setRevision(value=>value+1)};
}
export function useDecisions(scenario:AnalyticsScenario,jobId:string,decisionId:string){
  const {principal}=useDemoSession();const [revision,setRevision]=useState(0);
  const [state,setState]=useState<{loading:boolean;error?:string;data?:DecisionList;detail?:DecisionDetail}>({loading:true});
  useEffect(()=>{
    if(principal?.role!=='admin')return;let active=true;const controller=new AbortController();const timer=window.setTimeout(()=>controller.abort(),5000);setState({loading:true});
    async function load(){
      const query=new URLSearchParams({scenario});if(jobId)query.set('job_id',jobId);
      const data=await requestJson<DecisionList>('/admin/scheduler/decisions?'+query,controller.signal);assertAnalytics(data,'demo-scheduler-v1');
      const selected=decisionId||data.items[0]?.id;let detail:DecisionDetail|undefined;
      if(selected){const params=new URLSearchParams({scenario,at:data.snapshot_at});detail=await requestJson<DecisionDetail>('/admin/scheduler/decisions/'+encodeURIComponent(selected)+'?'+params,controller.signal);assertAnalytics(detail,'demo-scheduler-v1');
        if(detail.snapshot_at!==data.snapshot_at||detail.decision.id!==selected||detail.scenario!==scenario||detail.decision.origin!=='simulated'||detail.decision.evidence!=='synthetic_recorded_trace')throw new Error('Scheduler snapshot and decision evidence differ.');}
      if(active)setState({loading:false,data,detail});
    }
    void load().catch(error=>{if(active)setState({loading:false,error:controller.signal.aborted?'Scheduler request timed out.':error.message});}).finally(()=>window.clearTimeout(timer));
    return()=>{active=false;controller.abort();window.clearTimeout(timer);};
  },[scenario,jobId,decisionId,revision,principal?.id]);
  return {...state,refresh:()=>setRevision(value=>value+1)};
}

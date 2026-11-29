import {useEffect,useRef,useState,type ReactNode} from 'react';
import {Link} from 'react-router-dom';
import {requestJson,type Mode} from '../api';
import {useDemoSession} from '../dashboard/DemoSession';
import {ErrorState,LoadingState} from '../components/Feedback';
import {assertSimulated,timeLabel,type Clock} from './types';
import './operations.css';

export function useOperations<T extends {schema_version:1;origin:'simulated'}>(path:string|null){
 const [state,setState]=useState<{data?:T;loading:boolean;error?:string;partial?:boolean}>({loading:!!path});const [revision,setRevision]=useState(0);
 useEffect(()=>{if(!path){setState({loading:false});return;}let active=true;const controller=new AbortController();const timer=window.setTimeout(()=>controller.abort(),6000);setState({loading:true});
 requestJson<T>(path,controller.signal).then(data=>{assertSimulated(data);if(active&&!controller.signal.aborted)setState({data,loading:false});}).catch(error=>{if(active)setState({loading:false,error:controller.signal.aborted?'Operations request timed out.':error.message});}).finally(()=>window.clearTimeout(timer));
 return()=>{active=false;controller.abort();window.clearTimeout(timer);};},[path,revision]);
 return {...state,refresh:()=>setRevision(value=>value+1)};
}
export function useOperationMutation(){
 const {csrf}=useDemoSession();const [busy,setBusy]=useState(false),[error,setError]=useState('');const controller=useRef<AbortController|null>(null);const mounted=useRef(true);
 useEffect(()=>{mounted.current=true;return()=>{mounted.current=false;controller.current?.abort();};},[]);
 async function run<T>(path:string,body:unknown,method='POST'):Promise<T|null>{
  if(controller.current||!csrf)return null;
  const request=new AbortController();controller.current=request;setBusy(true);setError('');const timer=window.setTimeout(()=>request.abort(),6000);
  try{const result=await requestJson<T>(path,request.signal,{method,headers:{'Content-Type':'application/json','X-CSRF-Token':csrf},body:JSON.stringify(body)});return mounted.current?result:null;}
  catch(failure){if(mounted.current)setError(request.signal.aborted?'Result not confirmed: request timed out. Refresh before retrying.':(failure as Error).message);return null;}
  finally{window.clearTimeout(timer);controller.current=null;if(mounted.current)setBusy(false);}
 }
 return {run,busy,error,clearError:()=>setError('')};
}
export function OperationsAccess({mode,children}:{mode:Mode;children:ReactNode}){
 const {principal}=useDemoSession();
 if(mode!=='demo')return <section className="card ops-panel" aria-label="Operations safety boundary"><h2>Simulation disabled in {mode} mode</h2><p>Power and recovery controls are disabled. No real reboot, relay activation or ESP32 command is implemented. Electrical power and ESP32 connection are not measured here.</p><div className="ops-actions"><button disabled>SIMULATED power on</button><button disabled>SIMULATED power off</button><button disabled>SIMULATED recovery</button></div><p>Live alert evaluation is not connected. This workspace never substitutes demo data for actual observations.</p><Link to="/live">View separately authorized node and NFS observations</Link></section>;
 if(principal?.role!=='admin')return <section className="card ops-panel"><h2>Demo administrator required</h2><p>Choose Demo administrator in the Demo identity selector. Recovery infrastructure and alerts are withheld from student sessions.</p></section>;
 return <>{children}</>;
}
export function OperationsHeading({title,description}:{title:string;description:string}){return <div className="page-heading"><div><p className="eyebrow">Recovery lab · monitoring only</p><h1>{title}</h1><p>{description}</p></div><span className="phase-tag">SIMULATED · DEMO ONLY</span></div>;}
export function ClockNotice({clock}:{clock:Clock}){return <p className="ops-clock">Simulation clock: <strong>{timeLabel(clock.simulated_at)}</strong> · {clock.steps} evaluation steps. Evaluations advance 10 simulated seconds per step; they do not wait for wall time or poll hardware.</p>;}
export function OperationFeedback({loading,error,refresh}:{loading:boolean;error?:string;refresh:()=>void}){return <>{loading&&<LoadingState message="Loading monitoring-local operations…"/>}{error&&<ErrorState message={error} onRetry={refresh}/>}</>;}
export function MutationFeedback({error,message}:{error:string;message:string}){return <>{error&&<div className="feedback error" role="alert"><strong>Operation not confirmed</strong><p>{error}</p></div>}{message&&<p className="ops-success" role="status">{message}</p>}</>;}

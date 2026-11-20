import { Link,useSearchParams } from 'react-router-dom';
import { ErrorState,LoadingState } from '../components/Feedback';
import { useDemoSession } from '../dashboard/DemoSession';
import { StateBadge } from '../dashboard/MetricCard';
import { AnalyticsControls } from './AnalyticsControls';
import { analyticsScenarios,type AnalyticsScenario } from './types';
import { useDecisions } from './useAnalytics';
import './analytics.css';
const bytes=(value:number|null)=>value===null?'Not recorded':(value/1e6).toFixed(2)+' MB';
export function SchedulerPage(){
  const {principal}=useDemoSession();const [query,setQuery]=useSearchParams();
  const scenario=(Object.hasOwn(analyticsScenarios,query.get('scenario')||'')?query.get('scenario'):'standard')as AnalyticsScenario;
  function set(values:Record<string,string>){const next=new URLSearchParams(query);for(const[key,value]of Object.entries(values))value?next.set(key,value):next.delete(key);setQuery(next);}
  const result=useDecisions(scenario,query.get('job_id')||'',query.get('decision')||'');const decision=result.detail?.decision;
  return <>
    <div className="page-heading"><div><p className="eyebrow">Scheduler observations · demo only</p><h1>Scheduler Decisions</h1><p>Recorded candidate, allocation and locality evidence. No scheduling policy is run.</p></div></div>
    {principal?.role!=='admin'?<section className="card inspector-panel"><h2>Demo administrator required</h2><p>Global scheduler traces require Demo administrator using the Demo identity selector.</p></section>:<>
      <AnalyticsControls scenario={scenario} setScenario={id=>set({scenario:id})} loading={result.loading} refresh={result.refresh}/>
      {result.loading&&<LoadingState message="Loading recorded scheduler decisions…"/>}{result.error&&<ErrorState message={result.error} onRetry={result.refresh}/>}
      {result.data&&<><p className="snapshot-line">SIMULATED RECORDED TRACES · demo-scheduler-v1 · {result.data.snapshot_at}</p><div className="analytics-filters"><label>Job<select aria-label="Scheduler job filter" value={query.get('job_id')||''} onChange={event=>set({job_id:event.target.value,decision:''})}><option value="">All recorded jobs</option>{result.data.job_ids.map(id=><option key={id}>{id}</option>)}</select></label></div>
        <section className="card inspector-panel analytics-panel" aria-label="Scheduler decision history"><h2>Decision history</h2><div className="table-wrap"><table><thead><tr><th>Recorded / decision</th><th>Job / attempt</th><th>Selected workers</th><th>Trace completeness</th></tr></thead><tbody>{result.data.items.map(item=><tr key={item.id}><td><button className="table-link" onClick={()=>set({decision:item.id})}>{item.id}</button><small>{item.observed_at}</small></td><td>{item.job_id}<small>Attempt {item.attempt??'not recorded'}</small></td><td>{item.selected_workers===null?'Not recorded':item.selected_workers.join(', ')||'None selected (recorded)'}</td><td><StateBadge state={item.trace_status}/></td></tr>)}</tbody></table></div></section>
      </>}
      {decision&&<>
        <section className="card inspector-panel analytics-panel" aria-label="Scheduler decision detail"><div className="section-heading"><h2>{decision.id}</h2><StateBadge state={decision.trace_status}/></div><p>Recorded demo trace · {decision.observed_at} · <Link to={'/jobs/'+decision.job_id+'?scenario='+scenario}>{decision.job_id}</Link></p>
          <dl className="decision-facts"><div><dt>Policy recorded</dt><dd>{decision.policy||'Not recorded'}</dd></div><div><dt>Requested workers</dt><dd>{decision.requested_workers}</dd></div><div><dt>Cores per worker</dt><dd>{decision.requested_cores_per_worker??'Not recorded'}</dd></div><div><dt>Memory per worker</dt><dd>{bytes(decision.requested_memory_bytes_per_worker)}</dd></div><div><dt>Selected workers</dt><dd>{decision.selected_workers===null?'Not recorded':decision.selected_workers.join(', ')||'None selected (recorded)'}</dd></div><div><dt>Selected transfer estimate</dt><dd>{bytes(decision.selected_remote_bytes_estimate)}</dd></div></dl>
          <h3>Decision reasons</h3>{decision.recorded_reasons===null?<p className="analytics-quality">Decision reasons not recorded. No historical reason is inferred from present-day resources or cache state.</p>:decision.recorded_reasons.length?<ul>{decision.recorded_reasons.map(reason=><li key={reason}>{reason}</li>)}</ul>:<p>No explanatory text in the recorded trace.</p>}<p>{decision.note}</p></section>
        <section className="card inspector-panel analytics-panel" aria-label="Scheduler candidate workers"><h2>Candidate workers and constraints</h2><p>Resources and Application cache locality are observations captured with this decision. Unknown eligibility remains unknown.</p>
          {decision.candidates===null?<p>Candidate workers, constraint results and cache locality were not recorded.</p>:<div className="table-wrap"><table><thead><tr><th>Worker</th><th>Eligibility / selection</th><th>Available cores / RAM</th><th>CPU</th><th>Application cache / required</th><th>Remote estimate</th><th>Recorded candidate reasons</th></tr></thead><tbody>{decision.candidates.map(item=><tr key={item.worker_id}><td>{item.worker_id}</td><td>{item.eligible===null?'Not recorded':item.eligible?'Eligible (recorded)':'Excluded (recorded)'}<small>{decision.selected_workers===null?'Selection not recorded':decision.selected_workers.includes(item.worker_id)?'Selected':'Not selected'}</small></td><td>{item.available_cores??'Not recorded'} cores<small>{bytes(item.available_memory_bytes)}</small></td><td>{item.cpu_percent===null?'Not recorded':item.cpu_percent.toFixed(1)+'%'}</td><td>{bytes(item.cached_bytes)} / {bytes(item.required_bytes)}<small>{item.cache_evidence.replaceAll('_',' ')}</small></td><td>{bytes(item.remote_bytes_estimate)}</td><td>{item.recorded_reasons?.join(' ')||'Not recorded'}</td></tr>)}</tbody></table></div>}
          <p className="analytics-quality">{decision.transfer_estimate_basis} Do not add Linux FS-Cache or NFS throughput. No estimated transfer time is fabricated.</p></section>
      </>}
    </>}
  </>;
}

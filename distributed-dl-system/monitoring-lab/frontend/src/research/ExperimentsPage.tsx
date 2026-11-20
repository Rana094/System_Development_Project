import {useSearchParams} from 'react-router-dom';
import {ErrorState,LoadingState} from '../components/Feedback';
import {ComparisonCharts} from './ComparisonCharts';
import {ExperimentForm} from './ExperimentForm';
import {Downloads,Filters,useResearch} from './shared';
import {format,type Experiments} from './types';
import './research.css';
export function ExperimentsPage(){
 const [query,setQuery]=useSearchParams();const origin=query.get('origin')==='user_reported'?'user_reported':'simulated',cohort=query.get('cohort')||'',baseline=query.get('baseline')||'NFS Only';
 const params=new URLSearchParams({origin,baseline,...(cohort?{cohort}:{})});const result=useResearch<Experiments>('/experiments?'+params);
 const set=(key:string,value:string)=>{const next=new URLSearchParams(query);if(key==='origin')next.delete('cohort');value?next.set(key,value):next.delete(key);setQuery(next);};
 return <div className="research"><div className="page-heading"><div><p className="eyebrow">Research workspace</p><h1>Experiments</h1><p>Compare controlled runs across storage and scheduling strategies.</p></div><button className="button secondary" onClick={result.refresh} disabled={result.loading}>Refresh</button></div>
 <p className="research-provenance">{origin==='simulated'?'SIMULATED EXPERIMENTS · fixed backend fixtures, not real results':'USER-REPORTED · UNVERIFIED · no real measurements are collected by this application'}</p>
 <Filters {...{origin,cohort,baseline,set}} cohorts={result.data?.cohorts||[]}/>
 {result.loading&&<LoadingState message="Loading experiment records…"/>}{result.error&&<ErrorState message={result.error} onRetry={result.refresh}/>}
 {result.data&&<><div className="research-summary"><strong>{result.data.items.length} runs</strong><span>{result.data.cohorts.length} metadata cohorts</span><span>{result.data.comparison.groups.length} strategies</span></div><Downloads path={'/experiments/export?'+new URLSearchParams({origin,...(cohort?{cohort}:{})})} label="Export records"/>
 <ComparisonCharts comparison={result.data.comparison} origin={origin}/>
 <section className="card research-panel"><h2>Run records</h2>{!result.data.items.length?<p>No records in this scope. Create or import user-reported observations below.</p>:<div className="table-wrap"><table><thead><tr><th>Run / date</th><th>Strategy / cache</th><th>Dataset / workers</th><th>Protocol / conditions</th><th>Preparation</th><th>Transfer</th><th>Throughput</th><th>Total time</th></tr></thead><tbody>{result.data.items.map(row=><tr key={row.id}><td><details><summary>{row.name}</summary><p>{row.run_key} · {row.origin}<br/>{row.recorded_at}<br/>Owner: {row.owner}</p></details></td><td>{row.scheduling_strategy}<small>{row.cache_condition}</small></td><td>{row.dataset_id}<small>{row.dataset_version} · {format(row.dataset_bytes,'bytes')} · {row.worker_count} workers</small></td><td>{row.comparison_protocol}<small>{row.workload}<br/>{row.network_conditions}</small></td><td>{format(row.preparation_seconds,'seconds')}</td><td>{format(row.transfer_bytes,'bytes')}</td><td>{format(row.training_samples_per_second,'samples/second')}</td><td>{format(row.execution_seconds,'seconds')}</td></tr>)}</tbody></table></div>}</section></>}
 <ExperimentForm saved={result.refresh}/></div>;
}

import {useSearchParams} from 'react-router-dom';
import {useDemoSession} from '../dashboard/DemoSession';
import {ErrorState,LoadingState} from '../components/Feedback';
import {Downloads,Filters,useResearch} from './shared';
import {format,type Report,type Experiments} from './types';
import './research.css';
const catalog=[['cluster','Cluster performance'],['nfs','NFS performance'],['cache','Cache efficiency'],['jobs','Job execution'],['recovery','Fault recovery'],['experiments','Experiment comparison'],['alerts','Alerts']];
export function ReportsPage(){const {principal}=useDemoSession();const [query,setQuery]=useSearchParams();
 const kind=query.get('kind')||'jobs',origin=query.get('origin')==='user_reported'?'user_reported':'simulated',cohort=query.get('cohort')||'',baseline=query.get('baseline')||'NFS Only';
 const allowed=catalog.filter(([id])=>principal?.role==='admin'||['jobs','experiments'].includes(id));const permitted=allowed.some(([id])=>id===kind);
 const params=new URLSearchParams(kind==='experiments'?{origin,baseline,...(cohort?{cohort}:{})}:{});
 const result=useResearch<Report>(permitted?'/reports/'+kind+'?'+params:null);
 const cohorts=useResearch<Experiments>(kind==='experiments'?'/experiments?origin='+origin:null);
 const set=(key:string,value:string)=>{const next=new URLSearchParams(query);if(key==='origin')next.delete('cohort');value?next.set(key,value):next.delete(key);setQuery(next);};
 return <div className="research"><div className="page-heading"><div><p className="eyebrow">Evidence and exports</p><h1>Reports</h1><p>Point-in-time summaries with explicit provenance, units and unavailable values.</p></div><button className="button secondary" onClick={result.refresh} disabled={result.loading||!permitted}>Refresh report</button></div>
 <label className="research-metric">Report type<select value={permitted?kind:''} onChange={e=>set('kind',e.target.value)}>{!permitted&&<option value="">Select an authorized report</option>}{allowed.map(([id,title])=><option key={id} value={id}>{title}</option>)}</select></label>
 {principal?.role!=='admin'&&<p>Students can export owned jobs and experiments. Infrastructure, recovery and alerts require Demo administrator.</p>}
 {kind==='experiments'&&<Filters {...{origin,cohort,baseline,set}} cohorts={cohorts.data?.cohorts||[]}/>}
 {!permitted&&<p role="alert">This report requires an authorized report type or Demo administrator.</p>}{result.loading&&<LoadingState message="Preparing report…"/>}{result.error&&<ErrorState message={result.error} onRetry={result.refresh}/>}
 {result.data&&<section className="card research-panel"><p className="research-provenance">{result.data.watermark}</p><h2>{result.data.title}</h2><p>{result.data.snapshot_at} · {principal?.role==='admin'?'All authorized records':'Your owned records'}</p><p>{result.data.note}</p><Downloads path={'/reports/'+kind+'/export?'+new URLSearchParams({...Object.fromEntries(params),snapshot_at:result.data.snapshot_at})} label="Download report"/>
 {!result.data.rows.length?<p>No recorded data. No zero-valued health or performance result has been inferred.</p>:<div className="table-wrap"><table><thead><tr><th>Entity / source</th><th>Metric</th><th>Value</th><th>Quality / origin</th><th>Sample / scope</th></tr></thead><tbody>{result.data.rows.map((row,i)=><tr key={i}><td>{row.entity}<small>{row.source_id}</small></td><td>{row.metric}</td><td>{typeof row.value==='number'?format(row.value,row.unit):row.value??'Unavailable'}<small>{row.unit}</small></td><td>{row.status}<small>{row.origin}</small></td><td>{row.sample_at}<small>{row.note}</small></td></tr>)}</tbody></table></div>}</section>}</div>;
}

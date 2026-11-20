import { Link,useParams,useSearchParams } from 'react-router-dom';
import { ErrorState,LoadingState } from '../components/Feedback';
import { useDemoSession } from '../dashboard/DemoSession';
import { StateBadge } from '../dashboard/MetricCard';
import { cacheBytes,cacheCount,cachePercent,cacheScenarios,type CacheScenario,type Dataset,type WorkerCoverage } from './types';
import { useCache } from './useCache';
import './cache.css';

function CoverageBar({value,label}:{value:number|null;label:string}){
  return <div className="cache-coverage">{value===null?<div className="cache-track"/>:<meter className="cache-track" aria-label={label} min={0} max={100} value={Math.min(100,Math.max(0,value))}/>}<span>{value===null?'Unknown':cachePercent(value)}</span></div>;
}
function CacheStat({label,value,note}:{label:string;value:string;note:string}){
  return <article className="card metric-card" aria-label={label}><div className="metric-label">{label}</div><strong className="metric-value">{value}</strong><p className="metric-detail">{note}</p></article>;
}
function DatasetDetail({dataset,worker,setWorker}:{dataset:Dataset;worker:string;setWorker:(id:string)=>void}){
  const selected=dataset.workers.find(row=>row.worker_id===worker)||dataset.workers[0];
  return <>
    <section className="card inspector-panel cache-dataset-profile"><h2>{dataset.name}</h2><p>Version {dataset.version} · Application cache · simulated · observed {dataset.observed_at}</p>
      <p>{dataset.logical_file_paths} logical file paths · {dataset.unique_objects} unique content objects · Required unique payload {cacheBytes(dataset.required_bytes)}</p>
      <code>Manifest: {dataset.manifest_sha256}</code><p>Fully cached workers: {dataset.cached_workers.join(', ')||'None proven'}. Unknown coverage: {dataset.unknown_workers.join(', ')||'None'}.</p></section>
    <section className="card inspector-panel" aria-label="Dataset worker distribution"><h2>Dataset worker distribution</h2><p>Application cache · verified logical content. Local/remote figures describe one full staging pass, not measured traffic.</p>
      <div className="table-wrap"><table><thead><tr><th>Worker</th><th>Inventory</th><th>Coverage</th><th>Local bytes</th><th>Remote required</th><th>Estimated savings</th></tr></thead><tbody>{dataset.workers.map(row=><tr key={row.worker_id}><td><button className="table-link" onClick={()=>setWorker(row.worker_id)}>{row.worker_id}</button></td>
        <td><StateBadge state={row.inventory_status==='stale'?'stale_inventory':row.inventory_status}/></td><td><CoverageBar value={row.coverage_percent} label={`${row.worker_id} dataset coverage`}/><small>{row.coverage_state} · {row.complete_objects}/{row.unique_objects} objects complete</small></td>
        <td>{cacheBytes(row.local_bytes)}</td><td>{cacheBytes(row.remote_required_bytes)}</td><td>{cacheBytes(row.transfer_savings_estimate_bytes)}<small>One full reuse estimate</small></td></tr>)}</tbody></table></div></section>
    <FileEvidence row={selected} setWorker={setWorker}/>
  </>;
}
function FileEvidence({row,setWorker}:{row:WorkerCoverage;setWorker:(id:string)=>void}){
  return <section className="card inspector-panel" aria-label="File and chunk coverage"><div className="section-heading"><h2>File and chunk evidence</h2><label className="cache-picker">Inspect worker<select aria-label="Cache detail worker" value={row.worker_id} onChange={event=>setWorker(event.target.value)}>{['pi01','pi02','pi03'].map(id=><option key={id}>{id}</option>)}</select></label></div>
    <p>Complete files require digest/size verification. Partial bytes require matching verified manifest chunk ranges. Offsets use half-open [start, end) byte intervals; overlaps count once.</p>
    <div className="table-wrap"><table><thead><tr><th>File / aliases</th><th>Required</th><th>Verified cached</th><th>Evidence</th><th>State</th></tr></thead><tbody>{row.files?.map(file=><tr key={file.path}><td>{file.paths.join(' · ')}<small>{file.sha256||'Digest unavailable'}</small></td><td>{cacheBytes(file.size_bytes)}</td><td>{cacheBytes(file.cached_bytes)}{file.cached_bytes===null&&<small>Proven lower bound {cacheBytes(file.proven_lower_bound_bytes)}; total unknown</small>}</td>
      <td>{file.proof.replaceAll('_',' ')}<small>{file.verified_ranges.length?file.verified_ranges.map(([start,end])=>`[${start}, ${end})`).join(' ∪ '):'No verified byte ranges'}</small></td><td><StateBadge state={file.coverage_state}/><small>{file.quality_flags.map(flag=>flag.replaceAll('_',' ')).join(', ')}</small></td></tr>)}</tbody></table></div>
    {!row.files?.length&&<p>No file evidence in this manifest.</p>}</section>;
}

export function CachePage(){
  const {dataset}=useParams();const [query,setQuery]=useSearchParams();const {principal}=useDemoSession();
  const scenario=(Object.hasOwn(cacheScenarios,query.get('scenario')||'')?query.get('scenario'):'distribution')as CacheScenario;
  const module=query.get('module')==='fscache'?'fscache':'application';const worker=query.get('worker_id')||'pi01';const search=query.get('q')||'';
  const result=useCache(scenario,dataset);
  function set(values:Record<string,string>){const next=new URLSearchParams(query);for(const [key,value]of Object.entries(values))value?next.set(key,value):next.delete(key);setQuery(next);}
  const link=(id:string,workerId?:string)=>{const params=new URLSearchParams(query);params.delete('module');params.delete('q');if(workerId)params.set('worker_id',workerId);return '/cache/datasets/'+encodeURIComponent(id)+'?'+params;};
  const data=result.data,app=data?.application;
  const datasets=app?.datasets.filter(row=>(row.name+' '+row.id).toLowerCase().includes(search.toLowerCase()))||[];
  return <>
    <div className="page-heading"><div><p className="eyebrow">Storage analytics · demo only</p><h1>Cache Explorer</h1><p>Evidence-based dataset locality with separate cache-layer provenance.</p></div></div>
    {principal?.role!=='admin'?<section className="card inspector-panel"><h2>Demo administrator required</h2><p>Choose Demo administrator using the Demo identity selector to inspect cache infrastructure.</p></section>:<>
      <div className="cache-controls"><label>Demo scenario<select aria-label="Cache scenario" value={scenario} onChange={event=>set({scenario:event.target.value})}>{Object.entries(cacheScenarios).map(([id,label])=><option value={id} key={id}>{label}</option>)}</select></label><button className="button" disabled={result.loading} onClick={result.refresh}>↻ Refresh cache</button>{dataset&&<Link className="button quiet" to={'/cache?scenario='+scenario}>← All datasets</Link>}</div>
      <div className="cache-modules" role="tablist" aria-label="Cache analytics modules"><button role="tab" aria-selected={module==='application'} onClick={()=>set({module:''})}>Application Dataset Cache</button><button role="tab" aria-selected={module==='fscache'} onClick={()=>set({module:'fscache'})}>Linux FS-Cache Statistics</button></div>
      {result.loading&&<LoadingState message="Loading cache registry evidence…"/>}{result.error&&<ErrorState message={result.error} onRetry={result.refresh}/>}
      {data&&app&&<>
        <div className="cache-provenance" aria-label="Cache layer provenance"><span>Application cache · {app.source_id} · simulated</span><span>Linux FS-Cache · {data.fscache.source_id} · simulated</span><Link to="/nfs">NFS storage · separate view ↗</Link></div>
        <p className="scope-note">Snapshot {data.snapshot_at}. Independent cache fixture; no real inventory or kernel statistics read. Layers are not additive. MB = 1,000,000 bytes.</p>
        {module==='application'?<div role="tabpanel" className="cache-panel" aria-label="Application Dataset Cache">
          {app.registry_status!=='available'?<section className="card cache-unavailable" role="status"><h2>Cache registry unavailable</h2><p>{app.reason}</p><p>No zero-coverage or empty-cache conclusion can be drawn. Linux FS-Cache fixtures remain independently available.</p><button className="button" onClick={result.refresh}>Retry cache registry</button></section>:<>
            {dataset&&result.detail?<DatasetDetail dataset={result.detail.dataset} worker={worker} setWorker={id=>set({worker_id:id})}/>:<>
              <section className="card inspector-panel" aria-label="Application datasets"><div className="section-heading"><h2>Application datasets</h2><label className="cache-picker">Find dataset<input type="search" aria-label="Find cache dataset" value={search} maxLength={80} onChange={event=>set({q:event.target.value})} placeholder="Name or dataset ID"/></label></div>
                <p>Fully cached means every required unique object is proven. 500 MB of a 502 MB dataset can be whole files or verified chunks; bytes alone are not proof.</p>
                {datasets.length?<div className="table-wrap"><table><thead><tr><th>Dataset / version</th><th>Required unique payload</th><th>Fully cached workers</th><th>Partial / unknown</th></tr></thead><tbody>{datasets.map(row=><tr key={row.id}><td><Link to={link(row.id)}>{row.name}</Link><small>{row.id} · v{row.version}</small></td><td>{cacheBytes(row.required_bytes)}</td><td>{row.cached_workers.join(', ')||'None proven'}</td><td>{row.partial_workers.join(', ')||'No partial replicas'}<small>{row.unknown_workers.length?'Unknown: '+row.unknown_workers.join(', '):'Metadata complete'}</small></td></tr>)}</tbody></table></div>:<p>No datasets match this search.</p>}</section>
              <section className="card inspector-panel" aria-label="Dataset locality matrix"><h2>Dataset locality matrix</h2><p>Application cache only · select a cell to inspect that worker’s file/chunk evidence.</p><div className="table-wrap"><table><thead><tr><th>Dataset</th>{['pi01','pi02','pi03'].map(id=><th key={id}>{id}</th>)}</tr></thead><tbody>{datasets.map(row=><tr key={row.id}><td>{row.name}</td>{row.workers.map(cell=><td key={cell.worker_id}><Link className={'cache-matrix-cell coverage-'+cell.coverage_state} aria-label={`Inspect ${row.id} on ${cell.worker_id}`} to={link(row.id,cell.worker_id)}>{cacheBytes(cell.cached_bytes)}<span>{cell.coverage_percent===null?'Unknown byte coverage':cachePercent(cell.coverage_percent)} · {cell.coverage_state}</span></Link></td>)}</tr>)}</tbody></table></div></section>
            </>}
            <section className="cache-workers" aria-label="Application worker storage">{app.workers.map(row=><article className="card inspector-panel" key={row.worker_id}><div className="section-heading"><h2>{row.worker_id}</h2><StateBadge state={row.inventory_status==='stale'?'stale_inventory':row.inventory_status}/></div><p className="cache-layer-label">Application cache · logical utilization</p><strong>{cacheBytes(row.logical_verified_bytes)} / {cacheBytes(row.capacity_bytes)}</strong><CoverageBar value={row.utilization_percent} label={`${row.worker_id} logical cache utilization`}/><p>Unique content across datasets, not a sum of dataset replicas.</p><dl><dt>Application hits / misses</dt><dd>{cacheCount(row.lookup_hits)} / {cacheCount(row.lookup_misses)}</dd><dt>Hit ratio</dt><dd>{cachePercent(row.hit_ratio_percent)}</dd><dt>Worker disk used / total</dt><dd>{cacheBytes(row.disk_used_bytes)} / {cacheBytes(row.disk_total_bytes)}</dd><dt>Physical cache allocation</dt><dd>Not measured</dd></dl><small>Observed {row.observed_at} · Epoch {row.epoch} · sequence {row.sequence} · {row.lookup_scope}</small></article>)}</section>
            <section className="card inspector-panel" aria-label="Cache eviction history"><h2>Application cache eviction history</h2><p>Explicit recorded eviction events only. Removed objects are not automatically classified as evictions; no eviction action is available.</p>
              {app.evictions.length?<div className="table-wrap"><table><thead><tr><th>Observed (UTC)</th><th>Worker</th><th>Logical bytes removed</th><th>Reason / source</th></tr></thead><tbody>{app.evictions.map(row=><tr key={row.id}><td>{row.observed_at}</td><td>{row.worker_id}</td><td>{cacheBytes(row.bytes_removed)}</td><td>{row.reason}<small>Application cache · simulated</small></td></tr>)}</tbody></table></div>:<p>No recorded eviction events in this fixture; this does not prove a lifetime total of zero.</p>}</section>
          </>}
        </div>:<div role="tabpanel" aria-label="Linux FS-Cache Statistics"><section className="card inspector-panel"><h2>Linux FS-Cache Statistics</h2><p>{data.fscache.scope}. Profile: {data.fscache.schema_profile}.</p><p>{data.fscache.note}</p></section>
          <div className="cache-fs-workers">{data.fscache.workers.map(row=><section className="card inspector-panel" key={row.worker_id} aria-label={`${row.worker_id} FS-Cache`}><div className="section-heading"><h2>{row.worker_id}</h2><StateBadge state={row.status}/></div><div className="cache-fs-stats"><CacheStat label={`${row.worker_id} FS-Cache reads`} value={cacheCount(row.read_operations_total)} note="Cumulative cache read operations; not lookup hits"/><CacheStat label={`${row.worker_id} FS-Cache writes`} value={cacheCount(row.write_operations_total)} note="Cumulative cache write operations; not lookup misses"/><CacheStat label={`${row.worker_id} FS-Cache culls`} value={cacheCount(row.objects_culled_total)} note="Kernel cache objects culled; not application evictions"/></div>
            <dl><dt>Backing-cache usage · separate layer</dt><dd>{cacheBytes(row.backing_used_bytes)}</dd><dt>Lookup hits / misses</dt><dd>{cacheCount(row.lookup_hits)} / {cacheCount(row.lookup_misses)}</dd><dt>Cache hit ratio</dt><dd>{cachePercent(row.hit_ratio_percent)}</dd></dl><p>{row.reason}</p><small>Linux FS-Cache · simulated · {row.observed_at} · epoch {row.counter_epoch||'unknown'}</small></section>)}</div>
        </div>}
        <details className="card cache-methodology"><summary>Coverage, provenance and savings methodology</summary><p>Application cache coverage uses immutable manifest sizes and fresh verified inventory. Whole files need digest/size verification. Chunks need a matching manifest chunk digest and byte range. Overlaps and aliases count once. Missing metadata means unknown, with any proven lower bound shown separately.</p><p>Local bytes and remote-required bytes are logical demand for one full staging pass. Estimated savings equals reusable application bytes for that pass; no future reuse or measured network reduction is claimed. Worker storage deduplicates shared content across datasets. Physical allocation can differ.</p><p>Linux FS-Cache is a different kernel layer; reads/writes are not hits/misses. NFS storage measures payload throughput in its own dashboard. These layers, storage figures, event counts and savings are never summed.</p></details>
      </>}
    </>}
  </>;
}

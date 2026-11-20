import { useSearchParams } from 'react-router-dom';
import { ErrorState, LoadingState } from '../components/Feedback';
import { useDemoSession } from '../dashboard/DemoSession';
import { HistoryChart } from '../dashboard/HistoryChart';
import { formatValue, MetricCard, StateBadge } from '../dashboard/MetricCard';
import { ranges, type Range } from '../dashboard/types';
import { NfsTopology } from './NfsTopology';
import { nfsChartSeries, nfsMetrics, nfsScenarios, type Scenario } from './types';
import { useNfs } from './useNfs';
import './nfs.css';

export function NfsPage() {
  const [query,setQuery]=useSearchParams();
  const scenario=(Object.hasOwn(nfsScenarios,query.get('scenario')||'')?query.get('scenario'):'healthy') as Scenario;
  const range=(Object.hasOwn(ranges,query.get('range')||'')?query.get('range'):'15m') as Range;
  const worker=query.get('worker_id')||'',mount=query.get('mount_id')||'',mountState=query.get('state')||'';
  const {principal}=useDemoSession();
  const result=useNfs(scenario,range,worker,mount,mountState);
  function set(values:Record<string,string>) {const next=new URLSearchParams(query);for(const [key,value]of Object.entries(values))value?next.set(key,value):next.delete(key);setQuery(next);}
  const clear=()=>set({worker_id:'',mount_id:'',state:''});
  const {data,history}=result;
  const resetPoints=new Set(history?.series.flatMap(series=>series.items.filter(item=>item.quality_flags.includes('counter_reset')).map(item=>item.sample_at))||[]).size;
  return <>
    <div className="page-heading dashboard-heading"><div><p className="eyebrow">Storage infrastructure · demo only</p><h1>NFS Storage Monitoring</h1>
      <p>Per-mount NFS payload and RPC observations, separated from Ethernet traffic.</p></div></div>
    {principal?.role!=='admin'?<section className="card inspector-panel"><h2>Demo administrator required</h2><p>Use the Demo identity selector to choose Demo administrator. NFS topology and infrastructure measurements are withheld from student sessions.</p></section>:<>
      <div className="nfs-controls"><label>NFS scenario<select aria-label="NFS scenario" value={scenario} onChange={event=>set({scenario:event.target.value})}>{Object.entries(nfsScenarios).map(([id,label])=><option key={id} value={id}>{label}</option>)}</select></label>
        <label>History range<select aria-label="NFS history range" value={range} onChange={event=>set({range:event.target.value})}>{Object.entries(ranges).map(([id,value])=><option key={id} value={id}>{value.label}</option>)}</select></label>
        <label>Client worker<select aria-label="NFS worker filter" value={worker} onChange={event=>set({worker_id:event.target.value,mount_id:''})}><option value="">All clients</option>{['pi01','pi02','pi03'].map(id=><option key={id}>{id}</option>)}</select></label>
        <label>Mount status<select aria-label="NFS mount status filter" value={mountState} onChange={event=>set({state:event.target.value})}><option value="">All mount states</option><option value="mounted">Mounted</option><option value="unavailable">Unavailable</option></select></label>
        <button className="button" disabled={result.loading} onClick={result.refresh}>↻ Refresh NFS</button></div>
      <p className="scope-note">Independent NFS scenario replay. It does not change or establish worker health in the cluster resource replay.</p>
      {result.loading&&<LoadingState message="Loading NFS counters and derived history…"/>}
      {result.error&&<ErrorState message={result.error} onRetry={result.refresh}/>}
      {data&&history&&<>
        <div className="nfs-health-grid"><article className="card inspector-panel"><h2>NFS health · client observations</h2><StateBadge state={data.summary.health}/><p>{data.summary.selected_mounts} selected of {data.summary.configured_mounts} configured demo mounts</p></article>
          <MetricCard label="Mounted filesystems" value={data.summary.mounted} detail={`${data.summary.unavailable} unavailable · ${data.summary.missing_rpc_mounts} missing RPC counters`}/>
          <article className="card inspector-panel"><h2>Server measurement</h2><strong>Not measured</strong><p>{data.server.name} supplies topology metadata only. No direct server counters or health probe.</p></article></div>
        <div className="snapshot-line"><span>SIMULATED NFS · {data.snapshot_at} · {data.window_seconds}s measurement windows</span><button className="button quiet" onClick={clear}>Clear mount filters</button></div>
        <NfsTopology data={data} selectWorker={id=>set({worker_id:id,mount_id:''})} selectMount={id=>set({mount_id:id})}/>
        <section className="card inspector-panel nfs-mount-section" aria-label="Mounted filesystem table"><div className="section-heading"><h2>Mounted filesystems</h2>
          <label className="nfs-mount-picker">Selected mount<select aria-label="NFS mount filter" value={mount} onChange={event=>set({mount_id:event.target.value})}><option value="">All selected client mounts</option>{data.mount_catalog.map(item=><option value={item.mount_id} key={item.mount_id}>{item.mount_id} · {item.mount_point}</option>)}</select></label></div>
          {data.mounts.length?<div className="table-wrap"><table><thead><tr><th>Client / mount</th><th>Server / export</th><th>Filesystem</th><th>Status / health</th><th>Read payload</th><th>Write payload</th><th>RPC RTT</th><th>Counter epoch</th></tr></thead><tbody>{data.mounts.map(row=><tr key={row.mount_id}>
            <td><button className="table-link" onClick={()=>set({mount_id:row.mount_id})}>{row.mount_id}</button><small className="row-subtitle">{row.mount_point}</small></td><td>{row.server_id}<small className="row-subtitle">{row.export}</small></td>
            <td>{row.filesystem} · {row.access}<small className="row-subtitle">Client mount scope</small></td><td><StateBadge state={row.state}/><small className="row-subtitle">{row.health}</small></td>
            <td>{formatValue(row.metrics['nfs.read.payload_rate'].value,'bytes/second')}</td><td>{formatValue(row.metrics['nfs.write.payload_rate'].value,'bytes/second')}</td><td>{formatValue(row.metrics['nfs.rpc.rtt'].value,'seconds')}</td><td>{row.counter_epoch}</td>
          </tr>)}</tbody></table></div>:<p className="empty-data">No mounts match these filters. Missing observations are not zero traffic.</p>}</section>
        {resetPoints>0&&<p className="nfs-quality" role="status">Counter reset detected at {resetPoints} sample {resetPoints===1?'boundary':'boundaries'}. Affected mount values are unavailable across the boundary; other covered mounts can still contribute.</p>}
        {data.mounts.length>0&&<><div className="metric-grid nfs-metrics">{(Object.keys(nfsMetrics)as(keyof typeof nfsMetrics)[]).map(name=><MetricCard key={name} label={nfsMetrics[name].label} metric={data.summary.metrics[name]}
          detail={`${data.summary.metrics[name].dimensions.covered_mounts}/${data.summary.metrics[name].dimensions.selected_mounts} mounts covered · simulated`}
          hint={`${nfsMetrics[name].legend}; ${nfsMetrics[name].unit}; ${data.window_seconds}s counter-delta window. Missing/reset samples are unavailable, not zero.`}/>)}</div>
          <div className="charts-grid nfs-charts">{(Object.keys(nfsMetrics)as(keyof typeof nfsMetrics)[]).map(name=><HistoryChart key={name} title={nfsMetrics[name].label} series={nfsChartSeries(history,name)} labels={[nfsMetrics[name].legend]}/>)}</div></>}
        <section className="card inspector-panel" aria-label="NFS worker comparison"><h2>Worker comparison · client mount counters</h2><p className="scope-note">Rates sum selected mounts; RTT weights cumulative duration by observation count. Server and client counters are never added together.</p>
          <div className="table-wrap"><table><thead><tr><th>Client</th><th>Selected mounts</th><th>READ payload</th><th>WRITE payload</th><th>RPC operations</th><th>RPC RTT</th><th>Retries</th></tr></thead><tbody>{data.worker_comparison.map(row=><tr key={row.worker_id}><td>{row.worker_id}</td><td>{row.selected_mounts||'No selected mounts'}</td>
            <td>{formatValue(row.metrics['nfs.read.payload_rate'].value,'bytes/second')}</td><td>{formatValue(row.metrics['nfs.write.payload_rate'].value,'bytes/second')}</td><td>{formatValue(row.metrics['nfs.rpc.operations_rate'].value,'operations/second')}</td><td>{formatValue(row.metrics['nfs.rpc.rtt'].value,'seconds')}</td><td>{formatValue(row.metrics['nfs.rpc.retransmissions_rate'].value,'retransmissions/second')}</td></tr>)}</tbody></table></div></section>
        <details className="card nfs-semantics"><summary>Counter semantics and measurement limits</summary><p>READ/WRITE counters measure NFS payload, not Ethernet bytes, syscall bytes, cache hits or RPC headers. Read-only input mounts correctly have zero writes; only the synthetic scratch export allows writes.</p>
          <p>Rates use cumulative deltas / elapsed seconds. Changed scope/epoch, counter decreases, missing baselines and unavailable mounts produce gaps. Zero RPC observations make mean RTT unavailable. Retry fraction is extra / all transmissions; it is not the nfsiostat percentage per operation.</p>
          <p>Every measurement is scoped to a client mount, namespace, source and counter epoch. History filters select mounts at the window end. Server metrics remain unavailable. No live collector is registered.</p></details>
      </>}
    </>}
  </>;
}

import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom';
import { ErrorState, LoadingState } from '../components/Feedback';
import { useDemoSession } from './DemoSession';
import { HistoryChart } from './HistoryChart';
import { formatValue, MetricCard, StateBadge } from './MetricCard';
import { useDashboard } from './useDashboard';
import { ranges, type Inspector, type Job, type Range, type Worker } from './types';

const tabs = ['overview', 'resources', 'processes', 'storage', 'network', 'nfs', 'jobs', 'logs'] as const;
const tabNames: Record<string, string> = {overview: 'Overview', resources: 'Resources', processes: 'Processes', storage: 'Storage', network: 'Network', nfs: 'NFS Mounts', jobs: 'Jobs', logs: 'Logs'};

function WorkerCard({worker, range}: {worker: Worker; range: Range}) {
  return <article className={`card worker-card worker-${worker.state}`}>
    <div className="worker-card-heading"><div><Link className="worker-name" to={`/nodes/${worker.id}?range=${range}`}>{worker.id}</Link><p>Raspberry Pi 5 · simulated</p></div><StateBadge state={worker.state} /></div>
    <div className="worker-mini-metrics"><div><span>CPU</span><strong>{formatValue(worker.metrics['node.cpu.utilization'].value, 'percent')}</strong></div>
      <div><span>RAM</span><strong>{formatValue(worker.metrics['node.memory.utilization'].value, 'percent')}</strong></div>
      <div><span>Temperature</span><strong>{formatValue(worker.metrics['node.temperature'].value, 'Celsius')}</strong></div></div>
    <p className="worker-last-seen">{worker.state === 'offline' ? 'No current observations' : worker.state === 'stale' ? 'Last-known observations · 90s old' : 'Fresh simulated observations'}</p>
    <Link className="worker-inspect" to={`/nodes/${worker.id}?range=${range}`}>Inspect {worker.id} <span aria-hidden="true">→</span></Link>
  </article>;
}

function JobsTable({jobs, scope}: {jobs: Job[]; scope: string}) {
  return <><p className="scope-note">{scope === 'own' ? 'Only jobs belonging to the selected demo student.' : 'All synthetic demo jobs.'}</p>
    {jobs.length ? <div className="table-wrap"><table><thead><tr><th>Job</th><th>Status</th><th>Worker</th><th>Owner</th></tr></thead><tbody>{jobs.map(job => <tr key={job.id}>
      <td><strong>{job.name}</strong><small className="row-subtitle">{job.id} · simulated</small></td><td><StateBadge state={job.state.toLowerCase()} /></td><td>{job.node_id || 'Not assigned'}</td><td>{job.owner}</td>
    </tr>)}</tbody></table></div> : <p className="empty-data">No visible jobs assigned to this worker.</p>}</>;
}

function DetailTabs({inspector, tab}: {inspector: Inspector; tab: string}) {
  const node = inspector.node;
  const metric = (name: string) => node.metrics['node.'+name];
  if (inspector.restricted_sections.includes(tab)) return <section className="card inspector-panel"><h2>Demo administrator required</h2><p>Switch the Demo identity selector to Demo administrator to inspect {tabNames[tab].toLowerCase()}. Student views do not receive these records.</p></section>;
  if (tab === 'overview') return <div className="node-overview-grid"><section className="card inspector-panel"><h2>Worker profile</h2><dl className="detail-list">
    <div><dt>Model</dt><dd>{node.model}</dd></div><div><dt>Architecture</dt><dd>{node.architecture}</dd></div><div><dt>CPU capacity</dt><dd>{node.cpu_cores} cores</dd></div><div><dt>Memory capacity</dt><dd>{formatValue(node.memory_bytes,'bytes')}</dd></div>
    <div><dt>Last seen</dt><dd>{node.last_seen_at}</dd></div><div><dt>Slot state</dt><dd>{node.allocation_state}{node.state === 'stale' ? ' (last known)' : ''}</dd></div></dl></section>
    <section className="card inspector-panel"><h2>Observation quality</h2><StateBadge state={node.state} /><p>All values are supplied by the backend demo replay.</p><p>{node.state === 'offline' ? 'The worker is offline in this scenario. Current measurements are unavailable; history shows gaps after reporting stops.' : node.state === 'stale' ? 'Resource values are retained from 90 seconds ago. This worker is excluded from fresh cluster summaries.' : 'This worker has fresh simulated data and contributes to cluster summaries.'}</p><p>Reachability does not establish physical power state. NFS mount metadata does not establish successful I/O.</p></section></div>;
  if (tab === 'resources') return <div className="metric-grid node-metric-grid">
    <MetricCard label="CPU utilization" metric={metric('cpu.utilization')} /><MetricCard label="RAM utilization" metric={metric('memory.utilization')} />
    <MetricCard label="Used RAM" metric={metric('memory.used')} /><MetricCard label="Available RAM" metric={metric('memory.available')} />
    <MetricCard label="Temperature" metric={metric('temperature')} /><MetricCard label="Root disk usage" metric={metric('disk.root.utilization')} />
  </div>;
  if (tab === 'network') return <><div className="metric-grid two-metrics"><MetricCard label="Receive throughput" metric={metric('network.rx_rate')} /><MetricCard label="Transmit throughput" metric={metric('network.tx_rate')} /></div><p className="scope-note">Synthetic NIC throughput in decimal Mbps. This is not NFS-specific wire bandwidth.</p></>;
  if (tab === 'jobs') return <section className="card inspector-panel"><h2>Assigned jobs · simulated</h2><JobsTable jobs={inspector.jobs} scope={inspector.job_scope} /></section>;
  if (node.state === 'offline') return <section className="card inspector-panel"><h2>No current {tabNames[tab].toLowerCase()} observations</h2><p>{node.id} is offline in this demo. Empty records are not a claim that the worker has no processes, mounts or logs.</p></section>;
  if (tab === 'processes') return <section className="card inspector-panel"><h2>Processes · synthetic fixtures</h2><p className="scope-note">Demonstration-only records. No operating-system process collector exists yet.</p><div className="table-wrap"><table><thead><tr><th>PID</th><th>Process</th><th>CPU</th><th>RAM</th><th>Observation</th></tr></thead><tbody>{inspector.processes?.map(row => <tr key={row.pid}><td>{row.pid}</td><td>{row.name}</td><td>{formatValue(row.cpu_percent,'percent')}</td><td>{formatValue(row.memory_bytes,'bytes')}</td><td>{row.status} · {row.observed_at}</td></tr>)}</tbody></table></div></section>;
  if (tab === 'storage') return <section className="card inspector-panel"><h2>Storage · simulated</h2><div className="table-wrap"><table><thead><tr><th>Filesystem</th><th>Mount</th><th>Total</th><th>Free</th><th>Observation</th></tr></thead><tbody>{inspector.storage?.map(row => <tr key={row.mount}><td>{row.filesystem}</td><td>{row.mount}</td><td>{formatValue(row.total_bytes,'bytes')}</td><td>{formatValue(row.free_bytes,'bytes')}</td><td>{row.status}</td></tr>)}</tbody></table></div></section>;
  if (tab === 'nfs') return <section className="card inspector-panel"><h2>NFS mounts · simulated</h2><p className="scope-note">Mount presence is separate from I/O health. No mount or file probe was performed.</p><div className="table-wrap"><table><thead><tr><th>Mount</th><th>State</th><th>Protocol / options</th><th>I/O status</th></tr></thead><tbody>{inspector.nfs_mounts?.map(row => <tr key={row.mount}><td>{row.mount}</td><td>{row.state} · {row.status}</td><td>{row.protocol}<small className="row-subtitle">{row.options}</small></td><td>{row.io_status}</td></tr>)}</tbody></table></div></section>;
  return <section className="card inspector-panel"><h2>Logs · synthetic fixtures</h2><p className="scope-note">These entries are backend demo fixtures, not files read from the original system.</p><div className="demo-logs">{inspector.logs?.map(row => <p key={row.id}><time>{row.observed_at}</time> <strong>{row.level}</strong> {row.message}</p>)}</div></section>;
}

export function Dashboard({nodeView = false}: {nodeView?: boolean}) {
  const {worker: routeWorker} = useParams();
  const [search, setSearch] = useSearchParams();
  const range = (search.get('range') && search.get('range')! in ranges ? search.get('range') : '15m') as Range;
  const tab = tabs.includes(search.get('tab') as typeof tabs[number]) ? search.get('tab')! : 'overview';
  const worker = nodeView ? routeWorker || 'pi01' : undefined;
  const {principal} = useDemoSession();
  const state = useDashboard(range, worker);
  const navigate = useNavigate();
  function query(key: string, value: string) {const next = new URLSearchParams(search); next.set(key,value); setSearch(next);}
  const heading = nodeView ? 'Pi Node Inspector' : 'Cluster Overview';
  const data = state.data;
  const summary = data?.overview.summary;
  return <>
    <div className="page-heading dashboard-heading"><div><p className="eyebrow">{nodeView ? 'Worker resources' : 'Cluster workspace'}</p><h1>{heading}</h1><p>{nodeView ? 'Inspect a worker’s simulated resources and observations.' : 'A consistent, backend-generated view of your demo cluster.'}</p></div>
      <div className="dashboard-controls">{nodeView && <label>Worker<select aria-label="Worker node" value={worker} onChange={event => navigate(`/nodes/${event.target.value}?range=${range}&tab=${tab}`)}>{['pi01','pi02','pi03'].map(id => <option key={id}>{id}</option>)}</select></label>}
        <label>Time range<select aria-label="Time range" value={range} onChange={event => query('range',event.target.value)}>{Object.entries(ranges).map(([key,value]) => <option key={key} value={key}>{value.label}</option>)}</select></label>
        <button className="button" onClick={state.refresh} disabled={state.loading}>↻ Refresh</button></div></div>
    <div className="snapshot-line"><span>SIMULATED · {data ? `Snapshot ${data.overview.snapshot_at}` : 'Waiting for backend snapshot'}</span><label className="auto-refresh"><input type="checkbox" checked={state.automatic} onChange={event => state.setAutomatic(event.target.checked)} />Auto refresh · 15s</label></div>
    {state.loading && <LoadingState message="Loading the deterministic demo snapshot…" />}
    {state.error && <ErrorState message={state.error} onRetry={state.refresh} />}
    {data && summary && <>
      {!nodeView && <><div className="metric-grid cluster-counts">
        <MetricCard label="Configured workers" value={summary.configured_workers} detail={`${summary.online_workers} online · ${summary.offline_workers} offline`} />
        <MetricCard label="Online workers" value={summary.online_workers} detail={`Includes ${summary.stale_workers} with stale reports`} />
        <MetricCard label="Offline workers" value={summary.offline_workers} detail="Reporting unavailable · not a power-state sensor" />
        <MetricCard label={summary.job_scope === 'own' ? 'Your running jobs' : 'Running jobs'} value={summary.running_jobs} detail={`${summary.queued_jobs} ${summary.job_scope === 'own' ? 'of your jobs' : 'jobs'} queued · simulated`} />
      </div><div className="section-heading"><div><h2>Cluster resources</h2><p>Fresh coverage: {summary.fresh_workers}/{summary.configured_workers} workers. Stale and offline workers are excluded.</p></div><span className="scope-chip">{principal?.role === 'admin' ? 'Demo administrator · cluster jobs' : 'Demo student · own jobs'}</span></div>
        <div className="metric-grid"><MetricCard label="CPU summary" metric={summary.metrics['cluster.cpu.utilization']} /><MetricCard label="RAM summary" metric={summary.metrics['cluster.memory.utilization']} />
          <MetricCard label="Network receive" metric={summary.metrics['cluster.network.rx_rate']} /><MetricCard label="Network transmit" metric={summary.metrics['cluster.network.tx_rate']} /></div>
        <div className="section-heading"><h2>Worker nodes</h2><Link to={`/nodes/pi01?range=${range}`}>Open node inspector →</Link></div>
        <div className="worker-grid">{data.overview.nodes.map(worker => <WorkerCard key={worker.id} worker={worker} range={range} />)}</div></>}
      {nodeView && data.inspector && <>
        <div className="node-state-bar"><strong>{worker}</strong><StateBadge state={data.inspector.node.state} /><span>{data.inspector.node.model}</span><span>Last seen {data.inspector.node.last_seen_at}</span></div>
        <div className="inspector-tabs" role="tablist" aria-label="Node inspector sections">{tabs.map((name,index) => <button key={name} role="tab" id={`tab-${name}`} aria-selected={tab === name} aria-controls="node-tab-panel" tabIndex={tab === name ? 0 : -1}
          onClick={() => query('tab',name)} onKeyDown={event => {if (event.key === 'ArrowRight' || event.key === 'ArrowLeft') {event.preventDefault(); const next = (index+(event.key === 'ArrowRight' ? 1 : -1)+tabs.length)%tabs.length; query('tab',tabs[next]); document.getElementById(`tab-${tabs[next]}`)?.focus();}}}>{tabNames[name]}</button>)}</div>
        <div role="tabpanel" id="node-tab-panel" aria-labelledby={`tab-${tab}`}><DetailTabs inspector={data.inspector} tab={tab} /></div>
      </>}
      {(!nodeView || ['overview','resources','network'].includes(tab)) && <div className="charts-grid">
        <HistoryChart title="CPU & RAM history" series={data.histories.slice(0,2)} labels={['CPU','RAM']} />
        <HistoryChart title="Network throughput" series={data.histories.slice(2)} labels={['Receive','Transmit']} />
      </div>}
      {!nodeView && <div className="overview-bottom"><section className="card inspector-panel"><h2>Recent events <span className="simulation-label">SIMULATED</span></h2><ul className="event-list">{data.overview.recent_events.map(event => <li key={event.id}><span className={`event-dot event-${event.level}`} /><div><p>{event.message}</p><time>{event.observed_at}</time></div></li>)}</ul></section>
        <section className="card inspector-panel"><h2>{summary.job_scope === 'own' ? 'Your demo jobs' : 'Demo job activity'}</h2><JobsTable jobs={data.overview.jobs} scope={summary.job_scope} /></section></div>}
    </>}
  </>;
}

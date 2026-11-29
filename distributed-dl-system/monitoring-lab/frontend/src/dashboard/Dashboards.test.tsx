import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { StrictMode } from 'react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { App } from '../App';
import { linePath } from './HistoryChart';
import { formatValue } from './MetricCard';
import type { Metric, Worker } from './types';

// Fixed API fixtures for UI tests only. Production data always comes from Flask.
const at = '2026-11-18T12:00:00Z';
const identities = [{id:'demo-student',owner:'demo-student',role:'student',name:'Demo student'},
  {id:'demo-admin',owner:'demo-admin',role:'admin',name:'Demo administrator'}];
let identity = identities[0];
let failOverview = false;
let holdOverview = false;
const fetchMock = vi.fn();

function metric(name: string, value: number | null, worker = 'pi01'): Metric {
  return {name, value, unit: name.includes('temperature') ? 'Celsius' : name.includes('rate') ? 'bits/second' : name.includes('utilization') ? 'percent' : 'bytes',
    kind:'gauge',scope:name.startsWith('cluster')?'cluster':'node',entity_id:worker,origin:'simulated',calculation:'observed',
    status:value === null ? 'unavailable' : worker==='pi02' ? 'stale' : 'fresh',source:{id:'demo-v1',adapter:'demo'},
    age_seconds:worker==='pi02'?90:0,observed_at:value===null?null:at,collected_at:at,sample_at:at,quality_flags:[]};
}
function node(id: string): Worker {
  const values: Record<string,number|null> = {'cpu.utilization':40,'memory.utilization':50,'memory.total':8*1024**3,
    'memory.used':4*1024**3,'memory.available':4*1024**3,'disk.root.utilization':43,'disk.root.total':64*1024**3,
    'disk.root.free':32*1024**3,'temperature':id==='pi02'?null:49,'network.rx_rate':20e6,'network.tx_rate':5e6};
  return {id,model:'Raspberry Pi 5 · demo fixture',architecture:'aarch64 (simulated)',cpu_cores:4,memory_bytes:8*1024**3,
    state:id==='pi03'?'offline':id==='pi02'?'stale':'online',allocation_state:'BUSY',origin:'simulated',last_seen_at:at,snapshot_at:at,
    metrics:Object.fromEntries(Object.entries(values).map(([name,value])=>['node.'+name,metric('node.'+name,id==='pi03'?null:value,id)]))};
}
function overview() {
  return {snapshot_at:at,origin:'simulated',nodes:['pi01','pi02','pi03'].map(node),summary:{configured_workers:3,online_workers:2,offline_workers:1,stale_workers:1,fresh_workers:1,
    running_jobs:identity.role==='admin'?2:1,queued_jobs:identity.role==='admin'?2:1,job_scope:identity.role==='admin'?'cluster':'own',
    metrics:Object.fromEntries(['cpu.utilization','memory.utilization','network.rx_rate','network.tx_rate'].map(name=>['cluster.'+name,metric('cluster.'+name,name.includes('rate')?20e6:40)]))},
    recent_events:[{id:'offline',node_id:'pi03',message:'pi03 stopped reporting in this replay.',level:'warning',observed_at:at,origin:'simulated'}],jobs:[]};
}
function inspector(id: string) {
  const admin = identity.role==='admin';
  const record = {origin:'simulated',status:'fresh',observed_at:at,demo_only:true};
  return {node:node(id),snapshot_at:at,origin:'simulated',detail_state:id==='pi03'?'unavailable':'fresh',
    restricted_sections:admin?[]:['processes','storage','nfs','logs'],job_scope:admin?'cluster':'own',jobs:[],
    processes:admin?[{...record,pid:4101,name:'python · demo trainer',cpu_percent:32,memory_bytes:512*1024**2}]:null,
    storage:admin?[{...record,filesystem:'Root filesystem',mount:'/',total_bytes:64*1024**3,free_bytes:32*1024**3}]:null,
    nfs_mounts:admin?[{...record,mount:'/srv/mlnfs/inputs',state:'mounted',protocol:'NFS 4.1',options:'ro,noexec',io_status:'untested'}]:null,
    logs:admin?[{...record,id:'log1',level:'INFO',message:'[DEMO] No real worker was contacted.'}]:null};
}
const envelope = (data: unknown) => ({ok:true,json:async()=>({api_version:'1',mode:'demo',data})});
function open(path = '/') {render(<MemoryRouter initialEntries={[path]}><App /></MemoryRouter>);}

beforeEach(() => {
  identity = identities[0]; failOverview = false; holdOverview = false; fetchMock.mockReset();
  fetchMock.mockImplementation(async (input: string, options: RequestInit = {}) => {
    const url = new URL(input,'http://localhost');
    const path=url.pathname.replace('/api/monitoring/v1','');
    if (path==='/capabilities') return envelope({mode:'demo',phase:2,features:{collectors:false,live_sources:false,demo_dashboards:true}});
    if (path==='/auth/session') return envelope({principal:identity,csrf:'csrf-demo',demo_identities:identities});
    if (path==='/auth/login') {
      identity=identities.find(item=>item.id===JSON.parse(String(options.body)).identity)!;
      return envelope({principal:identity,csrf:'rotated'});
    }
    if (path==='/overview') {
      if (holdOverview) return new Promise(()=>{});
      if (failOverview) return {ok:false,json:async()=>({api_version:'1',mode:'demo',error:{message:'Demo snapshot unavailable'}})};
      return envelope(overview());
    }
    if (path.startsWith('/nodes/')) return envelope(inspector(decodeURIComponent(path.split('/').at(-1)!)));
    if (path==='/metrics/history') {
      const name=url.searchParams.get('name')!; const worker=url.searchParams.get('entity_id')!;
      const value=worker==='pi03'?null:name.includes('rate')?20e6:40;
      return envelope({items:[{...metric(name,value,worker),sample_at:'2026-11-18T11:59:45Z'},metric(name,value,worker)],name,
        scope:url.searchParams.get('scope'),entity_id:worker,from:url.searchParams.get('from'),to:at,step_seconds:Number(url.searchParams.get('step_seconds')),origin:'simulated'});
    }
    throw new Error('Unexpected test URL '+input);
  });
  vi.stubGlobal('fetch',fetchMock);
});
afterEach(()=>{vi.unstubAllGlobals();vi.useRealTimers();});

describe('demo cluster and node dashboards',()=>{
  it('shows configured/online/offline, worker cards, scoped jobs and resource charts',async()=>{
    open(); await screen.findByText('Fresh coverage: 1/3 workers. Stale and offline workers are excluded.');
    expect(within(screen.getByRole('article',{name:'Configured workers'})).getByText('3')).toBeTruthy();
    expect(screen.getByRole('article',{name:'Your running jobs'})).toBeTruthy();
    for (const id of ['pi01','pi02','pi03']) expect(screen.getByRole('link',{name:`Inspect ${id}`})).toBeTruthy();
    expect(screen.getByRole('region',{name:'CPU & RAM history'})).toBeTruthy();
    expect(screen.getByText('pi03 stopped reporting in this replay.')).toBeTruthy();
  });
  it('navigates to an offline worker and never renders missing CPU as zero',async()=>{
    open(); await userEvent.click(await screen.findByRole('link',{name:'Inspect pi03'}));
    await screen.findByText('The worker is offline in this scenario. Current measurements are unavailable; history shows gaps after reporting stops.');
    await userEvent.click(screen.getByRole('tab',{name:'Resources'}));
    expect(within(screen.getByRole('article',{name:'CPU utilization'})).getByText('—')).toBeTruthy();
    expect(within(screen.getByRole('article',{name:'CPU utilization'})).queryByText('0.0%')).toBeNull();
  });
  it('renders a missing thermal metric and stale CPU distinctly',async()=>{
    open('/nodes/pi02?tab=resources');
    await screen.findByRole('article',{name:'Temperature'});
    expect(within(screen.getByRole('article',{name:'Temperature'})).getByText('—')).toBeTruthy();
    expect(within(screen.getByRole('article',{name:'Temperature'})).getByText('Unavailable · no measurement')).toBeTruthy();
    expect(within(screen.getByRole('article',{name:'CPU utilization'})).getByText(/Stale · last observation 90s/)).toBeTruthy();
  });
  it('changes nodes while preserving selected tab and time range',async()=>{
    open('/nodes/pi01?tab=resources&range=1h'); await screen.findByRole('article',{name:'Temperature'});
    await userEvent.selectOptions(screen.getByRole('combobox',{name:'Worker node'}),'pi02');
    await waitFor(()=>expect(screen.getByRole('combobox',{name:'Worker node'}).getAttribute('value') || (screen.getByRole('combobox',{name:'Worker node'}) as HTMLSelectElement).value).toBe('pi02'));
    await waitFor(()=>expect(within(screen.getByRole('article',{name:'CPU utilization'})).getByText(/Stale · last observation 90s/)).toBeTruthy());
    expect(screen.getByRole('tab',{name:'Resources'}).getAttribute('aria-selected')).toBe('true');
    expect((screen.getByRole('combobox',{name:'Time range'}) as HTMLSelectElement).value).toBe('1h');
  });
  it('changes the requested historical range and uses the backend snapshot end',async()=>{
    open(); await screen.findByRole('link',{name:'Inspect pi01'});
    await userEvent.selectOptions(screen.getByRole('combobox',{name:'Time range'}),'1h');
    await waitFor(()=>expect(fetchMock.mock.calls.some(([url])=>String(url).includes('step_seconds=30'))).toBe(true));
    const calls=fetchMock.mock.calls.filter(([url])=>String(url).includes('step_seconds=30'));
    const query=new URL(String(calls[0][0]),'http://localhost').searchParams;
    expect(query.get('from')).toBe('2026-11-18T11:00:00.000Z');
    expect(query.get('to')).toBe(at);
  });
  it('refreshes the backend rather than generating frontend values',async()=>{
    open(); await screen.findByRole('link',{name:'Inspect pi01'});
    await userEvent.click(screen.getByRole('button',{name:/Refresh/}));
    await screen.findByRole('link',{name:'Inspect pi01'});
    expect(fetchMock.mock.calls.filter(([url])=>String(url).endsWith('/overview'))).toHaveLength(2);
  });
  it('supports periodic refresh when explicitly enabled',async()=>{
    open(); await screen.findByRole('link',{name:'Inspect pi01'});
    vi.useFakeTimers(); fireEvent.click(screen.getByRole('checkbox',{name:'Auto refresh · 15s'}));
    await act(async()=>{await vi.advanceTimersByTimeAsync(15000);});
    expect(fetchMock.mock.calls.filter(([url])=>String(url).endsWith('/overview'))).toHaveLength(2);
  });
  it('renders fetch errors without fabricating measurements and retries',async()=>{
    failOverview=true;open();await screen.findByText('Demo snapshot unavailable');
    expect(screen.queryByRole('article',{name:'CPU summary'})).toBeNull();
    failOverview=false;await userEvent.click(screen.getByRole('button',{name:'Try again'}));
    await screen.findByRole('article',{name:'CPU summary'});
  });
  it('shows dashboard loading while data is pending',async()=>{
    holdOverview=true;open();await screen.findByText('Loading the deterministic demo snapshot…');
    expect(screen.queryByRole('article',{name:'CPU summary'})).toBeNull();
  });
  it('ignores an aborted StrictMode bootstrap instead of showing a stale timeout error',async()=>{
    const implementation=fetchMock.getMockImplementation()!;
    let bootstrapCalls=0;
    fetchMock.mockImplementation((input,options: RequestInit={})=>{
      if (String(input).endsWith('/auth/session') && bootstrapCalls++===0) return new Promise((_resolve,reject)=>
        options.signal?.addEventListener('abort',()=>reject(new DOMException('Aborted','AbortError'))));
      return implementation(input,options);
    });
    render(<StrictMode><MemoryRouter><App /></MemoryRouter></StrictMode>);
    await screen.findByRole('article',{name:'CPU summary'});
    expect(screen.queryByText('Demo session request timed out.')).toBeNull();
  });
  it('keeps privileged inspector tabs restricted until explicit demo admin selection',async()=>{
    open('/nodes/pi01?tab=processes');await screen.findByRole('heading',{name:'Demo administrator required'});
    expect(screen.queryByText('python · demo trainer')).toBeNull();
    await userEvent.selectOptions(screen.getByRole('combobox',{name:'Demo identity'}),'demo-admin');
    await screen.findByText('python · demo trainer');
    const login=fetchMock.mock.calls.find(([url])=>String(url).endsWith('/auth/login'))!;
    expect(login[1].headers['X-CSRF-Token']).toBe('csrf-demo');
    await userEvent.selectOptions(screen.getByRole('combobox',{name:'Demo identity'}),'demo-student');
    await screen.findByRole('heading',{name:'Demo administrator required'});
    expect(screen.queryByText('python · demo trainer')).toBeNull();
  });
  it('implements all eight inspector tabs with simulated records and NFS I/O distinction',async()=>{
    identity=identities[1];open('/nodes/pi01');await screen.findByRole('heading',{name:'Worker profile'});
    for (const name of ['Overview','Resources','Processes','Storage','Network','NFS Mounts','Jobs','Logs']) {
      await userEvent.click(screen.getByRole('tab',{name}));
      expect(screen.getByRole('tab',{name}).getAttribute('aria-selected')).toBe('true');
      if (name==='NFS Mounts') expect(screen.getByText('untested')).toBeTruthy();
      if (name==='Logs') expect(screen.getByText('[DEMO] No real worker was contacted.')).toBeTruthy();
    }
  });
  it('keeps unrelated feature routes as honest placeholders',async()=>{
    open('/jobs');await screen.findByRole('heading',{name:'Not implemented yet'});
    expect(screen.queryByRole('heading',{name:'Cluster Overview'})).toBeNull();
  });
  it('exposes history units in keyboard-accessible sample tooltips and tables',async()=>{
    open();await screen.findByRole('region',{name:'CPU & RAM history'});
    fireEvent.change(screen.getByRole('slider',{name:'Inspect CPU & RAM history sample'}),{target:{value:'0'}});
    expect(screen.getByText(/CPU 40.0% · RAM 40.0% · simulated/)).toBeTruthy();
    const chart=screen.getByRole('region',{name:'CPU & RAM history'});
    expect(chart.querySelector('tbody')).toBeNull();
    await userEvent.click(within(chart).getByText('View accessible data table'));
    await within(chart).findByText('CPU (percent)');
    expect(chart.querySelector('tbody')).not.toBeNull();
  });
  it('does not bridge missing points and formats units without fabricated zeros',()=>{
    const path=linePath([metric('node.cpu.utilization',40),metric('node.cpu.utilization',null),metric('node.cpu.utilization',60)],100);
    expect(path.match(/M/g)).toHaveLength(2);expect(path).not.toContain('L');
    expect(formatValue(null,'percent')).toBe('—');
    expect(formatValue(8*1024**3,'bytes')).toBe('8.00 GiB');
    expect(formatValue(20e6,'bits/second')).toBe('20.00 Mbps');
  });
});

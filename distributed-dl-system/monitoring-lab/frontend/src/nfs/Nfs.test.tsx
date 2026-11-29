import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { App } from '../App';
import { chartMaximum, linePath } from '../dashboard/HistoryChart';
import { displayMagnitude, displayUnit, formatValue } from '../dashboard/MetricCard';
import { nfsChartSeries, nfsMetrics, type NfsHistory, type NfsMetric, type NfsMount, type NfsSnapshot } from './types';

// Fixed response fixtures for UI tests. Production derives all values in Flask.
const at='2026-11-19T12:00:00.000000Z';
const identities=[{id:'demo-student',owner:'demo-student',role:'student',name:'Demo student'},
  {id:'demo-admin',owner:'demo-admin',role:'admin',name:'Demo administrator'}];
let identity=identities[1];
let failure=false,hold=false,mismatch=false;
const fetchMock=vi.fn();
const catalog=['pi01-inputs','pi02-inputs','pi03-inputs','pi01-scratch'].map(mount_id=>({mount_id,
  worker_id:mount_id.slice(0,4),server_id:'demo-nfs-server',export:mount_id.endsWith('scratch')?'/demo/scratch':'/demo/inputs',
  mount_point:mount_id.endsWith('scratch')?'/srv/demo-nfs/scratch':'/srv/demo-nfs/inputs',namespace_id:'demo-'+mount_id.slice(0,4),
  access:mount_id.endsWith('scratch')?'rw' as const:'ro' as const,filesystem:'nfs4'}));
function metric(name:string,value:number|null,ids:string[]):NfsMetric {
  return {name,value,unit:nfsMetrics[name as keyof typeof nfsMetrics].unit,kind:'gauge',origin:'simulated',calculation:'derived',
    scope:ids.length===1?'mount':'nfs_selection',entity_id:ids.length===1?ids[0]:'nfs-selection',
    source:{id:'demo-nfs-v1',adapter:'demo_nfs'},status:value===null?'unavailable':'fresh',age_seconds:value===null?null:0,
    observed_at:value===null?null:at,collected_at:at,sample_at:at,quality_flags:[],reset_id:'demo-v1',window_seconds:15,
    dimensions:{mount_ids:ids,covered_mounts:value===null?0:ids.length,selected_mounts:ids.length}};
}
function snapshot(query=new URLSearchParams()):NfsSnapshot {
  const scenario=query.get('scenario')||'healthy';
  const mounts=catalog.filter(row=>(!query.get('worker_id')||row.worker_id===query.get('worker_id'))&&(!query.get('mount_id')||row.mount_id===query.get('mount_id'))).map(row=>{
    const state=scenario==='unavailable_mount'&&row.worker_id==='pi03'?'unavailable' as const:'mounted' as const;
    const missing=scenario==='missing_rpc'&&row.worker_id==='pi02';
    const values=[2*1024**2,row.access==='rw'?1024**2:0,120,scenario==='slow_server'?.25:.004,scenario==='retransmission_spike'?84:.12,scenario==='retransmission_spike'?41:.1];
    return {...row,role:'client' as const,state,health:state==='unavailable'?'unavailable':missing?'unknown':['slow_server','retransmission_spike'].includes(scenario)?'degraded':'healthy',
      observed_at:at,counter_epoch:'demo-v1',origin:'simulated' as const,counters:{read_payload_bytes_total:'9007199254740993'},
      metrics:Object.fromEntries(Object.keys(nfsMetrics).map((name,index)=>[name,metric(name,state==='unavailable'||missing&&name.startsWith('nfs.rpc')?null:values[index],[row.mount_id])]))};
  }).filter(row=>!query.get('state')||row.state===query.get('state'));
  const aggregate=(rows:NfsMount[])=>Object.fromEntries(Object.keys(nfsMetrics).map(name=>{
    const valid=rows.map(row=>row.metrics[name].value).filter((value):value is number=>value!==null);
    const value=valid.length?(name.endsWith('rtt')||name.endsWith('ratio')?valid[0]:valid.reduce((a,b)=>a+b,0)):null;
    return [name,metric(name,value,rows.map(row=>row.mount_id))];
  }));
  const server={id:'demo-nfs-server',name:'Demo NFS server',role:'server' as const,status:'not_measured' as const,server_metrics_available:false as const,
    exports:[{path:'/demo/inputs',access:'ro'},{path:'/demo/scratch',access:'rw'}],note:'Metadata only'};
  return {schema_version:1,origin:'simulated',source_id:'demo-nfs-v1',snapshot_at:at,scenario:scenario as NfsSnapshot['scenario'],window_seconds:Number(query.get('step_seconds')||15),
    mount_catalog:catalog,mounts,server,summary:{health:mounts.some(row=>row.health==='unavailable')?'degraded':mounts[0]?.health||'unknown',configured_mounts:4,
      selected_mounts:mounts.length,mounted:mounts.filter(row=>row.state==='mounted').length,unavailable:mounts.filter(row=>row.state==='unavailable').length,
      missing_rpc_mounts:mounts.filter(row=>row.metrics['nfs.rpc.rtt'].value===null).length,metrics:aggregate(mounts)},
    worker_comparison:['pi01','pi02','pi03'].map(worker_id=>{const rows=mounts.filter(row=>row.worker_id===worker_id);return {worker_id,role:'client',selected_mounts:rows.length,metrics:aggregate(rows)};}),
    topology:{server,clients:['pi01','pi02','pi03'].map(id=>({id,role:'client'})),edges:mounts.map(row=>({mount_id:row.mount_id,client_id:row.worker_id,server_id:row.server_id,export:row.export,access:row.access,state:row.state,health:row.health}))}};
}
function history(query=new URLSearchParams()):NfsHistory {
  const data=snapshot(query);
  return {schema_version:1,origin:'simulated',source_id:'demo-nfs-v1',role:'client',snapshot_at:at,mount_ids:data.mounts.map(row=>row.mount_id),
    series:Object.entries(data.summary.metrics).map(([name,row])=>({name,scope:row.scope,entity_id:row.entity_id,origin:'simulated',from:query.get('from')||'2026-11-19T11:45:00Z',to:at,
      step_seconds:Number(query.get('step_seconds')||15),items:[-30,-15,0].map((offset,index)=>({...row,sample_at:new Date(Date.parse(at)+offset*1000).toISOString(),
        value:query.get('scenario')==='counter_reset'&&index===1?null:row.value,quality_flags:query.get('scenario')==='counter_reset'&&index===1?['counter_reset']:[]}))}))};
}
const envelope=(data:unknown)=>({ok:true,json:async()=>({api_version:'1',mode:'demo',data})});
function open(path='/nfs'){render(<MemoryRouter initialEntries={[path]}><App/></MemoryRouter>);}
beforeEach(()=>{
  identity=identities[1];failure=false;hold=false;mismatch=false;fetchMock.mockReset();
  fetchMock.mockImplementation(async(input:string,options:RequestInit={})=>{
    const url=new URL(input,'http://localhost'),path=url.pathname.replace('/api/monitoring/v1','');
    if(path==='/capabilities')return envelope({mode:'demo',phase:3,features:{collectors:false,live_sources:false,demo_dashboards:true,nfs_dashboard:true}});
    if(path==='/auth/session')return envelope({principal:identity,csrf:'csrf-demo',demo_identities:identities});
    if(path==='/auth/login'){identity=identities.find(item=>item.id===JSON.parse(String(options.body)).identity)!;return envelope({principal:identity,csrf:'rotated'});}
    if(path==='/admin/nfs'){
      if(hold)return new Promise(()=>{});
      if(failure)return {ok:false,json:async()=>({api_version:'1',mode:'demo',error:{message:'NFS fixture unavailable'}})};
      return envelope(snapshot(url.searchParams));
    }
    if(path==='/admin/nfs/history'){const data=history(url.searchParams);if(mismatch)data.mount_ids=['wrong-mount'];return envelope(data);}
    throw new Error('Unexpected test URL '+input);
  });vi.stubGlobal('fetch',fetchMock);
});
afterEach(()=>vi.unstubAllGlobals());

describe('NFS page and mount filtering',()=>{
  it('withholds infrastructure and requests until an explicit administrator session',async()=>{
    identity=identities[0];open();await screen.findByRole('heading',{name:'Demo administrator required'});
    expect(fetchMock.mock.calls.some(([url])=>String(url).includes('/admin/nfs'))).toBe(false);
    await userEvent.selectOptions(screen.getByRole('combobox',{name:'Demo identity'}),'demo-admin');
    await screen.findByRole('region',{name:'Mounted filesystem table'});
    await userEvent.selectOptions(screen.getByRole('combobox',{name:'Demo identity'}),'demo-student');
    await screen.findByRole('heading',{name:'Demo administrator required'});
    expect(screen.queryByRole('region',{name:'Mounted filesystem table'})).toBeNull();
  });
  it('shows four mounts, six metric charts and client/server measurement boundaries',async()=>{
    open();const table=await screen.findByRole('region',{name:'Mounted filesystem table'});
    expect(within(table).getAllByRole('row')).toHaveLength(5);
    expect(screen.getByRole('heading',{name:'Server measurement'})).toBeTruthy();
    expect(screen.getByText('Not measured')).toBeTruthy();
    for(const {label}of Object.values(nfsMetrics))expect(screen.getByRole('region',{name:label})).toBeTruthy();
    const readonly=within(table).getByRole('row',{name:/pi01-inputs/});expect(within(readonly).getByText('0.00 MiB/s')).toBeTruthy();
    const scratch=within(table).getByRole('row',{name:/pi01-scratch/});expect(within(scratch).getByText('1.00 MiB/s')).toBeTruthy();
    expect(screen.getByText(/Per-mount NFS payload and RPC observations, separated from Ethernet traffic/)).toBeTruthy();
  });
  it('filters mounts through topology clients and selected mounts, and clears filters',async()=>{
    open();await screen.findByRole('region',{name:'NFS topology'});
    await userEvent.click(screen.getByRole('button',{name:'Filter NFS client pi01'}));
    await waitFor(()=>expect(within(screen.getByRole('region',{name:'Mounted filesystem table'})).getAllByRole('row')).toHaveLength(3));
    await userEvent.click(screen.getByRole('button',{name:'Select mount pi01-scratch'}));
    await waitFor(()=>expect(within(screen.getByRole('region',{name:'Mounted filesystem table'})).getAllByRole('row')).toHaveLength(2));
    expect((screen.getByRole('combobox',{name:'NFS mount filter'})as HTMLSelectElement).value).toBe('pi01-scratch');
    await userEvent.click(screen.getByRole('button',{name:'Clear mount filters'}));
    await waitFor(()=>expect(within(screen.getByRole('region',{name:'Mounted filesystem table'})).getAllByRole('row')).toHaveLength(5));
  });
  it('supports an empty state filter without claiming zero observed traffic',async()=>{
    open('/nfs?state=unavailable');await screen.findByText('No mounts match these filters. Missing observations are not zero traffic.');
    expect(screen.queryByRole('article',{name:'Read throughput'})).toBeNull();
  });
  it('renders an unavailable mount and missing RPC values as gaps, preserving payload values',async()=>{
    open('/nfs?scenario=unavailable_mount&worker_id=pi03');
    await screen.findByRole('region',{name:'Mounted filesystem table'});
    expect(within(screen.getByRole('article',{name:'Read throughput'})).getByText('—')).toBeTruthy();
    await userEvent.selectOptions(screen.getByRole('combobox',{name:'NFS scenario'}),'missing_rpc');
    await userEvent.selectOptions(screen.getByRole('combobox',{name:'NFS worker filter'}),'pi02');
    await waitFor(()=>expect(within(screen.getByRole('article',{name:'RPC round-trip time'})).getByText('—')).toBeTruthy());
    expect(within(screen.getByRole('article',{name:'Read throughput'})).getByText('2.00 MiB/s')).toBeTruthy();
  });
  it('shows slow-server and retransmission-spike scenario metrics',async()=>{
    open('/nfs?scenario=slow_server');await screen.findByRole('article',{name:'RPC round-trip time'});
    expect(within(screen.getByRole('article',{name:'RPC round-trip time'})).getByText('250.00 ms')).toBeTruthy();
    await userEvent.selectOptions(screen.getByRole('combobox',{name:'NFS scenario'}),'retransmission_spike');
    await waitFor(()=>expect(within(screen.getByRole('article',{name:'Retry fraction'})).getByText('41.0%')).toBeTruthy());
  });
  it('requests the chosen range at the snapshot end and refreshes from backend',async()=>{
    open();await screen.findByRole('region',{name:'Mounted filesystem table'});
    await userEvent.selectOptions(screen.getByRole('combobox',{name:'NFS history range'}),'1h');
    await waitFor(()=>expect(fetchMock.mock.calls.some(([url])=>String(url).includes('/history?')&&String(url).includes('step_seconds=30'))).toBe(true));
    const call=fetchMock.mock.calls.find(([url])=>String(url).includes('/history?')&&String(url).includes('step_seconds=30'))!;
    const query=new URL(String(call[0]),'http://localhost').searchParams;
    expect(query.get('from')).toBe('2026-11-19T11:00:00.000Z');expect(query.get('to')).toBe(at);
    await screen.findByRole('region',{name:'Mounted filesystem table'});
    const count=fetchMock.mock.calls.filter(([url])=>String(url).includes('/admin/nfs?')).length;
    await userEvent.click(screen.getByRole('button',{name:/Refresh NFS/}));await screen.findByRole('region',{name:'Mounted filesystem table'});
    expect(fetchMock.mock.calls.filter(([url])=>String(url).includes('/admin/nfs?'))).toHaveLength(count+1);
  });
  it('discloses reset gaps with keyboard-accessible chart units',async()=>{
    open('/nfs?scenario=counter_reset&mount_id=pi01-scratch');await screen.findByText(/Counter reset detected at 1 sample boundary/);
    fireEvent.change(screen.getByRole('slider',{name:'Inspect RPC round-trip time sample'}),{target:{value:'1'}});
    expect(screen.getByText(/Observation-weighted mean — · simulated/)).toBeTruthy();
    const chart=within(screen.getByRole('region',{name:'RPC round-trip time'}));
    await userEvent.click(chart.getByText('View accessible data table'));
    await chart.findByText('Observation-weighted mean (ms)');
  });
  it('shows loading, error and retry states without fixture substitution',async()=>{
    failure=true;open();await screen.findByText('NFS fixture unavailable');
    expect(screen.queryByRole('region',{name:'Mounted filesystem table'})).toBeNull();
    failure=false;await userEvent.click(screen.getByRole('button',{name:'Try again'}));await screen.findByRole('region',{name:'Mounted filesystem table'});
  });
  it('shows loading while a request is pending',async()=>{
    hold=true;open();await screen.findByText('Loading NFS counters and derived history…');
    expect(screen.queryByRole('article',{name:'Read throughput'})).toBeNull();
  });
  it('rejects mismatched snapshot/history scopes',async()=>{
    mismatch=true;open();await screen.findByText('NFS snapshot and history scopes differ. Refresh to retry.');
    expect(screen.queryByRole('region',{name:'Read throughput'})).toBeNull();
  });
});

describe('NFS chart transformation and units',()=>{
  it('preserves timestamps, nulls, scope and reset gaps without recomputing rates',()=>{
    const input=history(new URLSearchParams('scenario=counter_reset&mount_id=pi01-scratch'));
    const output=nfsChartSeries(input,'nfs.read.payload_rate');
    expect(output[0]).toBe(input.series[0]);expect(output[0].items[1].value).toBeNull();
    expect(linePath(output[0].items,3*1024**2).match(/M/g)).toHaveLength(2);
    expect(output[0].items[2].sample_at).toBe('2026-11-19T12:00:00.000Z');
  });
  it('rejects missing series, wrong units, actual sources and non-finite values',()=>{
    const missing=history();missing.series=[];expect(()=>nfsChartSeries(missing,'nfs.rpc.rtt')).toThrow();
    for(const patch of [{unit:'bits/second'},{value:NaN},{sample_at:'invalid'},{origin:'actual'},{source:{id:'ethernet',adapter:'nic'}}]){
      const bad=history();Object.assign(bad.series[0].items[0],patch);expect(()=>nfsChartSeries(bad,'nfs.read.payload_rate')).toThrow();
    }
  });
  it('scales subsecond RTT visibly and displays canonical units consistently',()=>{
    const rows=nfsChartSeries(history(),'nfs.rpc.rtt');expect(chartMaximum(rows,'seconds')).toBeCloseTo(.0046);
    expect(displayUnit('seconds')).toBe('ms');expect(displayMagnitude(.004,'seconds')).toBe(4);
    expect(formatValue(.004,'seconds')).toBe('4.00 ms');expect(formatValue(1024**2,'bytes/second')).toBe('1.00 MiB/s');
    expect(formatValue(.125,'retransmissions/second')).toBe('0.125 retries/s');expect(formatValue(null,'operations/second')).toBe('—');
  });
});

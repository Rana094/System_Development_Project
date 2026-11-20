import { fireEvent,render,screen,waitFor,within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { afterEach,beforeEach,describe,expect,it,vi } from 'vitest';
import { App } from '../App';
import fixtureData from './analytics-test-fixtures.json';
import { trainingSeries,type DecisionList,type DetailResponse,type JobsList,type LogResponse,type TrainingHistory } from './types';
import { linePath } from '../dashboard/HistoryChart';
const fixtures=fixtureData as unknown as Record<string,{listing:JobsList;details:Record<string,DetailResponse>;histories:Record<string,TrainingHistory>;logs:Record<string,LogResponse>;decisions:DecisionList}>;
const identities=[{id:'demo-student',owner:'demo-student',role:'student',name:'Demo student'},{id:'demo-admin',owner:'demo-admin',role:'admin',name:'Demo administrator'},{id:'demo-peer',owner:'demo-peer',role:'student',name:'Demo peer'}];
let identity=identities[0],fail=false,hold=false,mismatch=false;const fetchMock=vi.fn();
const envelope=(data:unknown)=>({ok:true,json:async()=>({api_version:'1',mode:'demo',data})});
const error=(message:string)=>({ok:false,json:async()=>({api_version:'1',mode:'demo',error:{message}})});
function open(path='/jobs'){render(<MemoryRouter initialEntries={[path]}><App/></MemoryRouter>);}
beforeEach(()=>{
 identity=identities[0];fail=false;hold=false;mismatch=false;fetchMock.mockReset();fetchMock.mockImplementation(async(input:string,options:RequestInit={})=>{
  const url=new URL(input,'http://localhost'),path=url.pathname.replace('/api/monitoring/v1','');
  if(path==='/capabilities')return envelope({mode:'demo',phase:5,features:{collectors:false,live_sources:false,demo_dashboards:true,job_analytics:true,scheduler_decisions:true}});
  if(path==='/auth/session')return envelope({principal:identity,csrf:'csrf-demo',demo_identities:identities});
  if(path==='/auth/login'){identity=identities.find(item=>item.id===JSON.parse(String(options.body)).identity)!;return envelope({principal:identity,csrf:'rotated'});}
  const scenario=url.searchParams.get('scenario')||'standard',fixture=fixtures[scenario]||fixtures.standard;
  if(path==='/jobs'){
   if(hold)return new Promise(()=>{});if(fail||scenario==='job_source_unavailable')return error('Job observations are unavailable.');
   const data=structuredClone(fixture.listing);data.scenario=scenario as JobsList['scenario'];data.items=data.items.filter(row=>identity.role==='admin'||row.owner===identity.owner);data.total_visible=data.items.length;
   data.status_counts=Object.fromEntries(['RUNNING','QUEUED','COMPLETED','FAILED'].map(status=>[status,data.items.filter(row=>row.status===status).length]));
   for(const key of ['status','execution','worker_id']){const value=url.searchParams.get(key);if(value)data.items=data.items.filter(row=>key==='worker_id'?row.workers.includes(value):row[key as 'status'|'execution']===value);}
   data.filtered_count=data.items.length;return envelope(data);
  }
  if(path.startsWith('/jobs/')){
   const id=path.split('/')[2],detail=structuredClone(fixture.details[id]);
   if(!detail||identity.role!=='admin'&&detail.job.owner!==identity.owner)return error('Job not found.');
   if(path.endsWith('/history')||path.endsWith('/logs')){
    const key=id+':'+(url.searchParams.get('attempt')||'none')+':'+(url.searchParams.get('rank')||'job');
    const data=structuredClone(path.endsWith('/history')?fixture.histories[key]:fixture.logs[key]);
    if(!data)return error('Attempt not recorded for this job.');
    if(mismatch)data.snapshot_at='2020-01-01T00:00:00Z';
    if('truncated'in data&&url.searchParams.get('level'))data.items=data.items.filter(row=>'level'in row&&row.level===url.searchParams.get('level')) as LogResponse['items'];
    return envelope(data);
   }
   return envelope(detail);
  }
  if(path.startsWith('/admin/scheduler/decisions')){
   if(scenario==='scheduler_source_unavailable')return error('Scheduler observations are unavailable.');
   const data=structuredClone(fixture.decisions);const id=path.split('/')[4];
   if(id){const decision=data.items.find(row=>row.id===id);return decision?envelope({schema_version:1,origin:'simulated',source_id:'demo-scheduler-v1',snapshot_at:data.snapshot_at,scenario,decision}):error('Scheduler decision not found.');}
   if(url.searchParams.get('job_id'))data.items=data.items.filter(row=>row.job_id===url.searchParams.get('job_id'));return envelope(data);
  }
  throw new Error('Unexpected test URL '+input);
 });vi.stubGlobal('fetch',fetchMock);
});
afterEach(()=>vi.unstubAllGlobals());

describe('Jobs & Training',()=>{
 it('renders authorized job table/status counts and filters status/allocation',async()=>{
  open();const table=await screen.findByRole('region',{name:'Job table'});expect(within(table).getAllByRole('row')).toHaveLength(4);
  expect(screen.queryByRole('link',{name:'Distributed experiment'})).toBeNull();
  await userEvent.selectOptions(screen.getByRole('combobox',{name:'Job status filter'}),'QUEUED');
  await waitFor(()=>expect(within(screen.getByRole('region',{name:'Job table'})).getAllByRole('row')).toHaveLength(2));
  expect(screen.getByText('Not allocated')).toBeTruthy();
  await userEvent.selectOptions(screen.getByRole('combobox',{name:'Job execution filter'}),'ddp');await screen.findByText('No jobs match these filters in your authorized scope.');
 });
 it('opens a job detail with training charts and latest progress',async()=>{
  open();await userEvent.click(await screen.findByRole('link',{name:'Image classifier'}));
  await screen.findByRole('region',{name:'Job profile'});expect(screen.getByRole('meter',{name:'Latest job training progress'}).getAttribute('value')).toBe('40');
  expect(screen.getByRole('article',{name:'Global step'}).textContent).toContain('240 steps');
  for(const name of ['Global step','Completed epochs','Training loss','Validation accuracy','Training throughput'])expect(screen.getByRole('region',{name:name+' history'})).toBeTruthy();
  expect(screen.getByRole('link',{name:'Training jobs'}).getAttribute('aria-current')).toBe('page');
 });
 it('keeps recovery attempts separate and passes the selected attempt to history/logs',async()=>{
  open('/jobs/demo-job-101');await screen.findByRole('region',{name:'Worker rank mapping'});
  await userEvent.selectOptions(screen.getByRole('combobox',{name:'Training attempt'}),'1');
  await waitFor(()=>expect(screen.getByRole('article',{name:'Global step'}).textContent).toContain('100 steps'));
  expect(fetchMock.mock.calls.some(([url])=>String(url).includes('/history?')&&String(url).includes('attempt=1'))).toBe(true);
  expect(screen.getByRole('region',{name:'Job profile'}).textContent).toContain('40.0%');
 });
 it('shows the DDP mapping and missing rank/synchronization metrics',async()=>{
  identity=identities[1];open('/jobs/demo-job-102');const mapping=await screen.findByRole('region',{name:'Worker rank mapping'});
  expect(within(mapping).getByRole('row',{name:'Rank 0 pi02 Instrumented'})).toBeTruthy();expect(within(mapping).getByRole('row',{name:/Rank 2 pi03 Unavailable/})).toBeTruthy();
  expect(screen.getByRole('region',{name:'DDP synchronization telemetry'}).textContent).toContain('Unavailable · not instrumented');
  expect(within(screen.getByRole('article',{name:'Training throughput'})).getByText('—')).toBeTruthy();
  await userEvent.selectOptions(screen.getByRole('combobox',{name:'Training rank scope'}),'1');
  await waitFor(()=>expect(screen.getByRole('article',{name:'Training throughput'}).textContent).toContain('samples/s'));
  await userEvent.selectOptions(screen.getByRole('combobox',{name:'Training rank scope'}),'2');
  await waitFor(()=>expect(within(screen.getByRole('article',{name:'Training loss'})).getByText('—')).toBeTruthy());
 });
 it('distinguishes committed checkpoints from incomplete DDP candidates',async()=>{
  identity=identities[1];open('/jobs/demo-job-102');const timeline=await screen.findByRole('region',{name:'Checkpoint timeline'});
  expect(within(timeline).getByText('3 / 3')).toBeTruthy();expect(within(timeline).getByText('2 / 3')).toBeTruthy();
  expect(within(timeline).getByText('Not a recoverable committed group')).toBeTruthy();
 });
 it('shows confirmed recovery while keeping physical fault latency unavailable',async()=>{
  open('/jobs/demo-job-101');const recovery=await screen.findByRole('region',{name:'Recovery timeline'});
  expect(within(recovery).getByText('Confirmed resume latency: 100.0 s')).toBeTruthy();expect(within(recovery).getByText('Fault-to-detection: Unavailable')).toBeTruthy();
  expect(within(recovery).getByText('checkpoint copied · attempt 2')).toBeTruthy();expect(within(recovery).getByText('training state restored · attempt 2')).toBeTruthy();
 });
 it('filters bounded training logs and searches loaded plain text',async()=>{
  open('/jobs/demo-job-101?attempt=1');await screen.findByRole('log',{name:'Training logs'});
  await userEvent.selectOptions(screen.getByRole('combobox',{name:'Training log level'}),'ERROR');
  await waitFor(()=>expect(screen.getByRole('log',{name:'Training logs'}).textContent).not.toContain('[INFO]'));
  expect(screen.getByRole('log',{name:'Training logs'}).textContent).toContain('[ERROR]');
  await userEvent.type(screen.getByRole('searchbox',{name:'Search training logs'}),'not-a-line');expect(screen.getByRole('log',{name:'Training logs'}).textContent).toContain('No recorded lines match');
 });
 it('shows queued job missing attempts rather than fabricated progress',async()=>{
  open('/jobs/demo-job-103');await screen.findByRole('heading',{name:'No training attempt recorded'});
  expect(screen.queryByRole('meter',{name:'Latest job training progress'})).toBeNull();
  expect(screen.queryByRole('region',{name:'Training loss history'})).toBeNull();
 });
 it('does not expose another owner detail and supports missing instrumentation',async()=>{
  open('/jobs/demo-job-101?scenario=missing_training_metrics');await screen.findByRole('article',{name:'Training loss'});
  expect(within(screen.getByRole('article',{name:'Training loss'})).getByText('—')).toBeTruthy();
  await userEvent.selectOptions(screen.getByRole('combobox',{name:'Demo identity'}),'demo-peer');await screen.findByText('Job not found.');
  expect(screen.queryByRole('region',{name:'Job profile'})).toBeNull();
 });
 it('shows source error/retry and pending loading honestly',async()=>{
  fail=true;open();await screen.findByText('Job observations are unavailable.');fail=false;
  await userEvent.click(screen.getByRole('button',{name:'Try again'}));await screen.findByRole('region',{name:'Job table'});
 });
 it('has a loading state before job data arrives',async()=>{
  hold=true;open();await screen.findByText('Loading job observations…');expect(screen.queryByRole('region',{name:'Job table'})).toBeNull();
 });
 it('rejects a history snapshot mismatch',async()=>{
  mismatch=true;open('/jobs/demo-job-101');await screen.findByText('Training snapshot and scope differ.');expect(screen.queryByRole('region',{name:'Job profile'})).toBeNull();
 });
 it('provides keyboard sample tooltips and validates attempt/rank provenance',async()=>{
  open('/jobs/demo-job-101');await screen.findByRole('region',{name:'Training loss history'});
  fireEvent.change(screen.getByRole('slider',{name:'Inspect Training loss history sample'}),{target:{value:'1'}});
  expect(within(screen.getByRole('region',{name:'Training loss history'})).getByText(/Training loss .* · simulated/)).toBeTruthy();
  const history=structuredClone(fixtures.standard.histories['demo-job-101:2:job']);const series=trainingSeries(history,'job.loss');
  series[0].items[1].value=null;expect(linePath(series[0].items,2).match(/M/g)).toHaveLength(2);
  Object.assign(series[0].items[0],{dimensions:{job_id:history.job_id,attempt:1,rank:null}});expect(()=>trainingSeries(history,'job.loss')).toThrow();
 });
});

describe('Scheduler Decisions',()=>{
 it('requires explicit demo-admin and withholds requests until selected',async()=>{
  open('/scheduler');await screen.findByRole('heading',{name:'Demo administrator required'});expect(fetchMock.mock.calls.some(([url])=>String(url).includes('/admin/scheduler'))).toBe(false);
  await userEvent.selectOptions(screen.getByRole('combobox',{name:'Demo identity'}),'demo-admin');await screen.findByRole('region',{name:'Scheduler decision history'});
 });
 it('shows recorded candidates/reasons and application-cache transfer estimates',async()=>{
  identity=identities[1];open('/scheduler?decision=decision-102');await screen.findByRole('region',{name:'Scheduler candidate workers'});
  expect(screen.getByRole('region',{name:'Scheduler decision detail'}).textContent).toContain('504.00 MB');
  expect(screen.getByText('[DEMO TRACE] Selected all3 eligible workers for the requested DDP group.')).toBeTruthy();
  const candidates=screen.getByRole('region',{name:'Scheduler candidate workers'});expect(within(candidates).getAllByRole('row')).toHaveLength(4);
 });
 it('leaves missing selection, candidates and historical reasons not recorded',async()=>{
  identity=identities[1];open('/scheduler?decision=decision-104');await screen.findByText('Decision reasons not recorded. No historical reason is inferred from present-day resources or cache state.');
  expect(screen.getByText('Candidate workers, constraint results and cache locality were not recorded.')).toBeTruthy();
 });
 it('filters recorded decisions and supports missing traces/source failure',async()=>{
  identity=identities[1];open('/scheduler');await screen.findByRole('region',{name:'Scheduler decision history'});
  await userEvent.selectOptions(screen.getByRole('combobox',{name:'Scheduler job filter'}),'demo-job-101');
  await waitFor(()=>expect(within(screen.getByRole('region',{name:'Scheduler decision history'})).getAllByRole('row')).toHaveLength(2));
  await userEvent.selectOptions(screen.getByRole('combobox',{name:'Analytics scenario'}),'missing_scheduler_information');await screen.findByText(/Decision reasons not recorded/);
  await userEvent.selectOptions(screen.getByRole('combobox',{name:'Analytics scenario'}),'scheduler_source_unavailable');await screen.findByText('Scheduler observations are unavailable.');
 });
});

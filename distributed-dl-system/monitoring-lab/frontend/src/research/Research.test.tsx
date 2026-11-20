import {fireEvent,render,screen,waitFor,within} from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import {MemoryRouter} from 'react-router-dom';
import {afterEach,beforeEach,describe,it,expect,vi} from 'vitest';
import {App} from '../App';
import fixtures from './research-test-fixtures.json';
import type {Experiments} from './types';
const identities=[{id:'demo-student',role:'student',owner:'demo-student',name:'Demo student'},{id:'demo-admin',role:'admin',owner:'demo-admin',name:'Demo administrator'},{id:'demo-peer',role:'student',owner:'demo-peer',name:'Demo peer'}];
let identity=identities[0],fail=false,hold=false,importFail=false;const mock=vi.fn();
const ok=(data:unknown)=>({ok:true,json:async()=>({api_version:'1',mode:'demo',data})});
function open(path='/experiments'){render(<MemoryRouter initialEntries={[path]}><App/></MemoryRouter>);}
beforeEach(()=>{identity=identities[0];fail=false;hold=false;importFail=false;mock.mockReset();mock.mockImplementation(async(input:string,options:RequestInit={})=>{
 const url=new URL(input,'http://localhost'),path=url.pathname.replace('/api/monitoring/v1','');
 if(path==='/capabilities')return ok({mode:'demo',phase:7,features:{collectors:false,live_sources:false,demo_dashboards:true,experiments:true,reports:true}});
 if(path==='/auth/session')return ok({principal:identity,csrf:'token',demo_identities:identities});
 if(path==='/auth/login'){identity=identities.find(i=>i.id===JSON.parse(String(options.body)).identity)!;return ok({principal:identity,csrf:'rotated'});}
 if(path==='/experiments/import')return importFail?{ok:false,json:async()=>({error:{message:'Duplicate run key; no records imported.'}})}:ok({count:2});
 if(path==='/experiments'&&options.method==='POST')return ok({count:1});
 if(fail)return {ok:false,json:async()=>({error:{message:'Experiment service unavailable.'}})};
 if(hold)return new Promise(()=>{});
 if(path==='/experiments'){
  const data=structuredClone(fixtures.experiments) as Experiments;
  if(url.searchParams.get('origin')==='user_reported'||identity.id==='demo-peer'){data.items=[];data.comparison.groups=[];data.comparison.valid=false;data.comparison.reasons=['No records in this scope.'];data.cohorts=[];}
  return ok(data);
 }
 if(path.startsWith('/reports/'))return ok({...fixtures.report,title:path.includes('alerts')?'Alerts':path.includes('experiments')?'Experiment comparison':'Job execution',rows:path.includes('alerts')?[]:fixtures.report.rows});
 throw Error('Unexpected path '+path);
 });vi.stubGlobal('fetch',mock);});
afterEach(()=>vi.unstubAllGlobals());

describe('Phase7 experiments',()=>{
 it('accepts phase7 capabilities and shows backend fixtures, bar and line charts',async()=>{open();await screen.findByText('12 runs');expect(screen.getByRole('img',{name:/Total execution bar chart; SIMULATED/})).toBeTruthy();expect(screen.getByRole('img',{name:/Total execution line chart/})).toBeTruthy();expect(screen.getByRole('heading',{name:'Multi-run comparison'})).toBeTruthy();expect(screen.getByText('SIMULATED fixtures')).toBeTruthy();});
 it('changes chart metric without inventing new values',async()=>{open();await screen.findByText('12 runs');await userEvent.selectOptions(screen.getByLabelText('Chart metric'),'transfer_bytes');expect(screen.getByRole('img',{name:/Transfer bar chart/})).toBeTruthy();expect(screen.getByRole('heading',{name:'Transfer · repeated runs'})).toBeTruthy();});
 it('filters origin and never shows simulated runs as submissions',async()=>{open();await screen.findByText('12 runs');await userEvent.selectOptions(screen.getByLabelText('Record provenance'),'user_reported');await screen.findByText('0 runs');expect(screen.queryByRole('img')).toBeNull();expect(screen.getByText(/USER-REPORTED · UNVERIFIED · no real measurements/)).toBeTruthy();expect(screen.getByRole('link',{name:'Export records CSV'}).getAttribute('href')).toContain('origin=user_reported');});
 it('sends baseline and cohort selectors to backend',async()=>{open();await screen.findByText('12 runs');await userEvent.selectOptions(screen.getByLabelText('Baseline'),'Hybrid Cache');await waitFor(()=>expect(mock.mock.calls.some(([path])=>String(path).includes('baseline=Hybrid+Cache'))).toBe(true));const select=screen.getByLabelText('Comparison cohort');await userEvent.selectOptions(select,fixtures.experiments.cohorts[0].id);await waitFor(()=>expect(mock.mock.calls.some(([path])=>String(path).includes('cohort='+fixtures.experiments.cohorts[0].id))).toBe(true));});
 it('submits a complete record with nullable measurements and CSRF',async()=>{open();await screen.findByText('12 runs');await userEvent.click(screen.getByText('Create a record'));
 const values={'Run key':'new-run','Experiment name':'Measured run','Dataset ID':'images','Immutable dataset version':'sha-v1','Dataset bytes':'502000000','Worker count':'3','Cache condition':'cold','Network conditions':'1Gbps','Training workload / steps / batch':'cnn600','Comparison protocol':'v1','Recorded at (timestamp with timezone)':'2026-11-20T10:00:00Z'};
 for(const [label,value]of Object.entries(values))fireEvent.change(screen.getByLabelText(label),{target:{value}});
 await userEvent.click(screen.getByRole('button',{name:'Save experiment'}));await screen.findByText(/Experiment saved as user-reported, unverified/);
 const call=mock.mock.calls.find(([path,options])=>path==='/api/monitoring/v1/experiments'&&options?.method==='POST');const body=JSON.parse(call![1].body);expect(body.origin).toBe('user_reported');expect(body.execution_seconds).toBeNull();expect(body.dataset_bytes).toBe(502000000);expect(call![1].headers['X-CSRF-Token']).toBe('token');});
 it('imports CSV as raw text with correct media type',async()=>{open();await screen.findByText('12 runs');await userEvent.upload(screen.getByLabelText('Import experiment file'),new File(['run_key,name\nrun,a'],'runs.csv',{type:'text/csv'}));await screen.findByText(/Imported 2 user-reported, unverified records/);const call=mock.mock.calls.find(([path])=>path.endsWith('/experiments/import'));expect(call![1].headers['Content-Type']).toBe('text/csv');expect(call![1].body).toBe('run_key,name\nrun,a');});
 it('imports JSON and surfaces atomic rejection',async()=>{importFail=true;open();await screen.findByText('12 runs');await userEvent.upload(screen.getByLabelText('Import experiment file'),new File(['{"records":[]}'],'runs.json',{type:'application/json'}));await screen.findByRole('alert');expect(screen.getByRole('alert').textContent).toContain('no records imported');});
 it('rejects oversized file before posting',async()=>{open();await screen.findByText('12 runs');await userEvent.upload(screen.getByLabelText('Import experiment file'),new File(['x'.repeat(65537)],'runs.csv',{type:'text/csv'}));await screen.findByText('Import exceeds64KiB.');expect(mock.mock.calls.some(([path])=>path.endsWith('/experiments/import'))).toBe(false);});
 it('shows error and retries',async()=>{fail=true;open();await screen.findByText('Experiment service unavailable.');fail=false;await userEvent.click(screen.getByRole('button',{name:'Try again'}));await screen.findByText('12 runs');});
 it('shows loading while a request is pending',async()=>{hold=true;open();await screen.findByText('Loading experiment records…');expect(screen.queryByText('12 runs')).toBeNull();});
 it('clears previous owner records on identity change',async()=>{open();await screen.findByText('12 runs');await userEvent.selectOptions(screen.getByLabelText('Demo identity'),'demo-peer');await screen.findByText('0 runs');expect(screen.queryByText('NFS Only · run1')).toBeNull();});
});

describe('Phase7 reports',()=>{
 it('restricts student types and anchors CSV/JSON exports to replay snapshot',async()=>{open('/reports');await screen.findByRole('heading',{name:'Job execution'});const select=screen.getByLabelText('Report type');expect(within(select).getAllByRole('option')).toHaveLength(2);expect(screen.getByText('SIMULATED · DEMO REPORT')).toBeTruthy();const link=screen.getByRole('link',{name:'Download report CSV'});expect(link.getAttribute('href')).toContain('snapshot_at=');expect(link.getAttribute('href')).toContain('format=csv');expect(screen.getByRole('link',{name:'Download report JSON'})).toBeTruthy();});
 it('offers seven report types to explicit admin and empty alerts are honest',async()=>{open('/reports');await screen.findByRole('heading',{name:'Job execution'});await userEvent.selectOptions(screen.getByLabelText('Demo identity'),'demo-admin');await waitFor(()=>expect(within(screen.getByLabelText('Report type')).getAllByRole('option')).toHaveLength(7));await userEvent.selectOptions(screen.getByLabelText('Report type'),'alerts');await screen.findByRole('heading',{name:'Alerts'});expect(screen.getByText(/No recorded data. No zero-valued health/)).toBeTruthy();});
 it('denies infrastructure deep links without issuing privileged requests',async()=>{open('/reports?kind=nfs');await screen.findByText('This report requires an authorized report type or Demo administrator.');expect(mock.mock.calls.some(([path])=>path.includes('/reports/nfs'))).toBe(false);});
 it('experiment report preserves provenance filters',async()=>{open('/reports?kind=experiments&origin=user_reported');await screen.findByRole('heading',{name:'Experiment comparison'});expect(screen.getByLabelText('Record provenance')).toHaveProperty('value','user_reported');expect(screen.getByRole('link',{name:'Download report JSON'}).getAttribute('href')).toContain('origin=user_reported');});
});

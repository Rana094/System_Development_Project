import {fireEvent,render,screen,waitFor,within} from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import {MemoryRouter} from 'react-router-dom';
import {afterEach,beforeEach,describe,it,expect,vi} from 'vitest';
import {App} from '../App';
import {livePath} from './LiveChart';
import type {LiveMetric} from './types';
import fixture from './live-test-fixtures.json';
const mock=vi.fn();let mode='live',role='admin',fail=false,hold=false,authFail=false;
const response=(data:unknown)=>({ok:true,json:async()=>({api_version:'1',mode,data})});
function open(path='/live'){render(<MemoryRouter initialEntries={[path]}><App/></MemoryRouter>);}
async function login(){await screen.findByRole('heading',{name:'Monitoring access'});fireEvent.change(screen.getByLabelText('Monitoring token'),{target:{value:'monitoring-test-token-'+ 'a'.repeat(32)}});await userEvent.click(screen.getByRole('button',{name:'Open live view'}));}
beforeEach(()=>{mode='live';role='admin';fail=false;hold=false;authFail=false;mock.mockReset();mock.mockImplementation(async(input:string,options:RequestInit={})=>{const path=new URL(input,'http://localhost').pathname;
 if(path.endsWith('/capabilities'))return response({mode,phase:8,features:{collectors:mode!=='demo',live_sources:mode!=='demo',live_monitoring:true,demo_dashboards:mode==='hybrid'}});
 if(path.endsWith('/live/session'))return authFail?{ok:false,json:async()=>({error:{message:'Independent monitoring token required.'}})}:response({role});
 if(fail)return {ok:false,json:async()=>({error:{message:'Cached view unavailable.'}})};
 if(hold)return new Promise(()=>{});
 if(path.endsWith('/live/overview'))return response(fixture.overview);
 if(path.endsWith('/live/nodes'))return response(fixture.nodes);
 if(path.endsWith('/live/history'))return response(fixture.history);
 throw Error('Unexpected path '+path);
 });vi.stubGlobal('fetch',mock);});
afterEach(()=>vi.unstubAllGlobals());

describe('Phase8 live workspace',()=>{
 it('demo /live opens no live request and explains disabled sources',async()=>{mode='demo';open();await screen.findByText('Live sources disabled in demo');expect(mock.mock.calls.map(([url])=>url)).toEqual(['/api/monitoring/v1/capabilities']);});
 it('requires separate token and does not fetch demo session',async()=>{open();await screen.findByRole('heading',{name:'Monitoring access'});expect(screen.getByLabelText('Monitoring token').getAttribute('type')).toBe('password');expect(mock.mock.calls.some(([url])=>url.includes('/auth/session'))).toBe(false);expect(mock.mock.calls.some(([url])=>url.includes('/live/overview'))).toBe(false);});
 it('shows actual data and collector/offline availability from backend',async()=>{open();await login();await screen.findByRole('heading',{name:'Workers'});expect(screen.getByText('Monitoring administrator')).toBeTruthy();expect(screen.getAllByText('Not configured').length).toBe(2);expect(screen.getAllByText('Electrical state unknown').length).toBe(3);expect(screen.getByRole('heading',{name:'pi01 · fresh'})).toBeTruthy();expect(screen.getByRole('img',{name:/Actual node.cpu.utilization history/})).toBeTruthy();});
 it('sends bearer only on live requests with cookies omitted',async()=>{open();await login();await screen.findByRole('heading',{name:'Workers'});for(const [url,options]of mock.mock.calls.filter(([url])=>url.includes('/live/'))){expect(options.credentials).toBe('omit');expect(options.headers.Authorization).toMatch(/^Bearer monitoring-test-token-/);}expect(sessionStorage.length).toBe(0);expect(localStorage.length).toBe(0);});
 it('restricts student to aggregate capacity and no infrastructure calls',async()=>{role='student';open();await login();await screen.findByText('Monitoring student · aggregate capacity only');expect(screen.queryByRole('heading',{name:'Workers'})).toBeNull();expect(mock.mock.calls.some(([url])=>url.includes('/live/nodes')||url.includes('/live/history'))).toBe(false);});
 it('hybrid live surface has actual labels and no synthetic identity authority',async()=>{mode='hybrid';open();await login();await screen.findByRole('heading',{name:'Workers'});expect(screen.getByText('Hybrid mode')).toBeTruthy();expect(screen.queryByLabelText('Demo identity')).toBeNull();expect(screen.getByRole('link',{name:'Return to separate SIMULATED dashboards'})).toBeTruthy();});
 it('changes node without inventing missing metrics',async()=>{open();await login();await screen.findByRole('heading',{name:'Workers'});await userEvent.selectOptions(screen.getByLabelText('Inspect node'),'pi03');await screen.findByRole('heading',{name:'pi03 · not_configured'});expect(screen.getByText('Per-core metrics unavailable from this source.')).toBeTruthy();expect(screen.getByText('Independent network counters unavailable.')).toBeTruthy();});
 it('shows client NFS scope, server metadata and explicit missing baselines',async()=>{open();await login();await screen.findByRole('heading',{name:'Workers'});await userEvent.click(screen.getByRole('button',{name:'NFS client mounts'}));await screen.findByRole('heading',{name:'NFS client mounts'});expect(screen.getByText('192.0.2.200')).toBeTruthy();expect(screen.getByText('/data')).toBeTruthy();expect(screen.getByText('mounted')).toBeTruthy();expect(screen.getByText(/No server host is assumed/)).toBeTruthy();expect(screen.getAllByText('I/O not_probed').length).toBe(1);});
 it('clears token and cached data on explicit logout',async()=>{open();await login();await screen.findByRole('heading',{name:'Workers'});await userEvent.click(screen.getByRole('button',{name:'Clear monitoring token'}));expect(screen.getByRole('heading',{name:'Monitoring access'})).toBeTruthy();expect(screen.queryByRole('heading',{name:'Workers'})).toBeNull();expect(screen.getByLabelText('Monitoring token')).toHaveProperty('value','');});
 it('handles authorization error without opening data view',async()=>{authFail=true;open();await login();await screen.findByText('Independent monitoring token required.');expect(screen.queryByRole('heading',{name:'Workers'})).toBeNull();});
 it('handles source/API error and manual retry',async()=>{fail=true;open();await login();await screen.findByText('Cached view unavailable.');fail=false;await userEvent.click(screen.getByRole('button',{name:'Try again'}));await screen.findByRole('heading',{name:'Workers'});});
 it('shows loading for a pending actual request',async()=>{hold=true;open();await login();await screen.findByText('Loading cached actual observations…');expect(screen.queryByRole('heading',{name:'Workers'})).toBeNull();});
 it('live /nodes/pi02 deep link selects that node',async()=>{open('/nodes/pi02');await login();await screen.findByRole('heading',{name:'pi02 · not_configured'});expect(screen.getByLabelText('Inspect node')).toHaveProperty('value','pi02');});
 it('actual chart splits unavailable gaps and uses capture timestamps',()=>{const points=[{value:1,sample_at:10},{value:null,sample_at:12},{value:2,sample_at:20}]as LiveMetric[];const path=livePath(points,3);expect(path.match(/M/g)).toHaveLength(2);expect(path).not.toContain('L');expect(path).toContain('600');});
});

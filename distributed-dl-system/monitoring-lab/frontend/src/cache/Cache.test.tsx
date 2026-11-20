import { render,screen,waitFor,within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { afterEach,beforeEach,describe,expect,it,vi } from 'vitest';
import { App } from '../App';
import fixtureData from './cache-test-fixtures.json';
import { assertCacheSnapshot,cacheBytes,cachePercent,type CacheDetail,type CacheScenario,type CacheSnapshot } from './types';

// Frozen backend-produced responses; tests do not generate coverage or random data.
const fixtures=fixtureData as unknown as Record<CacheScenario,{snapshot:CacheSnapshot;details:Record<string,CacheDetail>}>;
const identities=[{id:'demo-student',owner:'demo-student',role:'student',name:'Demo student'},
  {id:'demo-admin',owner:'demo-admin',role:'admin',name:'Demo administrator'}];
let identity=identities[1],fail=false,hold=false,mismatch=false;
const fetchMock=vi.fn();const envelope=(data:unknown)=>({ok:true,json:async()=>({api_version:'1',mode:'demo',data})});
function open(path='/cache'){render(<MemoryRouter initialEntries={[path]}><App/></MemoryRouter>);}
beforeEach(()=>{
  identity=identities[1];fail=false;hold=false;mismatch=false;fetchMock.mockReset();
  fetchMock.mockImplementation(async(input:string,options:RequestInit={})=>{
    const url=new URL(input,'http://localhost'),path=url.pathname.replace('/api/monitoring/v1','');
    if(path==='/capabilities')return envelope({mode:'demo',phase:4,features:{collectors:false,live_sources:false,demo_dashboards:true,nfs_dashboard:true,cache_explorer:true}});
    if(path==='/auth/session')return envelope({principal:identity,csrf:'csrf-demo',demo_identities:identities});
    if(path==='/auth/login'){identity=identities.find(item=>item.id===JSON.parse(String(options.body)).identity)!;return envelope({principal:identity,csrf:'rotated'});}
    const fixture=fixtures[(url.searchParams.get('scenario')||'distribution')as CacheScenario];
    if(path==='/admin/cache'){
      if(hold)return new Promise(()=>{});
      if(fail)return {ok:false,json:async()=>({api_version:'1',mode:'demo',error:{message:'Cache snapshot request failed'}})};
      return envelope(structuredClone(fixture.snapshot));
    }
    if(path.startsWith('/admin/cache/datasets/')){
      const detail=structuredClone(fixture.details[path.split('/').at(-1)!]);
      if(!detail)return {ok:false,json:async()=>({error:{message:'Dataset not found in this cache replay.'}})};
      if(mismatch)detail.snapshot_at='2020-01-01T00:00:00Z';
      return envelope(detail);
    }
    throw new Error('Unexpected test URL '+input);
  });vi.stubGlobal('fetch',fetchMock);
});
afterEach(()=>vi.unstubAllGlobals());

describe('Cache Explorer',()=>{
  it('protects cache infrastructure until explicit administrator selection',async()=>{
    identity=identities[0];open();await screen.findByRole('heading',{name:'Demo administrator required'});
    expect(fetchMock.mock.calls.some(([url])=>String(url).includes('/admin/cache'))).toBe(false);
    await userEvent.selectOptions(screen.getByRole('combobox',{name:'Demo identity'}),'demo-admin');
    await screen.findByRole('region',{name:'Dataset locality matrix'});
    await userEvent.selectOptions(screen.getByRole('combobox',{name:'Demo identity'}),'demo-student');
    await screen.findByRole('heading',{name:'Demo administrator required'});
    expect(screen.queryByRole('region',{name:'Dataset locality matrix'})).toBeNull();
  });
  it('shows a proven 502/500/0 MB distribution in the locality matrix',async()=>{
    open();const matrix=await screen.findByRole('region',{name:'Dataset locality matrix'});
    const row=within(matrix).getByRole('row',{name:/Training dataset · 502 MB/});
    expect(within(row).getByText('502.00 MB')).toBeTruthy();expect(within(row).getByText('500.00 MB')).toBeTruthy();expect(within(row).getByText('0.00 MB')).toBeTruthy();
    expect(within(row).getByText('99.60% · partial')).toBeTruthy();
    expect(screen.getByRole('link',{name:/NFS storage · separate view/})).toBeTruthy();
  });
  it('navigates from a matrix cell to worker-specific file evidence and back',async()=>{
    open();await userEvent.click(await screen.findByRole('link',{name:'Inspect demo-502 on pi02'}));
    const evidence=await screen.findByRole('region',{name:'File and chunk coverage'});
    expect((screen.getByRole('combobox',{name:'Cache detail worker'})as HTMLSelectElement).value).toBe('pi02');
    expect(within(evidence).getByRole('row',{name:/train.bin/}).textContent).toContain('500.00 MB');
    expect(within(evidence).getByRole('row',{name:/labels.bin/}).textContent).toContain('0.00 MB');
    expect(screen.getByRole('link',{name:'Cache registry'}).getAttribute('aria-current')).toBe('page');
    const call=fetchMock.mock.calls.find(([url])=>String(url).includes('/datasets/demo-502?'))!;
    expect(new URL(String(call[0]),'http://localhost').searchParams.get('at')).toBe(fixtures.distribution.snapshot.snapshot_at);
    await userEvent.click(screen.getByRole('link',{name:/All datasets/}));await screen.findByRole('region',{name:'Application datasets'});
  });
  it('shows verified chunk ranges and updates selected worker without recalculating bytes',async()=>{
    open('/cache/datasets/demo-502?scenario=verified_chunks&worker_id=pi02');
    const evidence=await screen.findByRole('region',{name:'File and chunk coverage'});
    expect(within(evidence).getByText('verified chunks')).toBeTruthy();expect(within(evidence).getByText('[0, 500000000)')).toBeTruthy();
    await userEvent.selectOptions(screen.getByRole('combobox',{name:'Cache detail worker'}),'pi03');
    expect(within(screen.getByRole('region',{name:'File and chunk coverage'})).getByText('0.00 MB')).toBeTruthy();
  });
  it('keeps missing metadata unknown with only a separate proven lower bound',async()=>{
    open('/cache/datasets/demo-502?scenario=missing_metadata');
    const evidence=await screen.findByRole('region',{name:'File and chunk coverage'});
    expect(within(evidence).getByText('missing manifest metadata')).toBeTruthy();
    const distribution=screen.getByRole('region',{name:'Dataset worker distribution'});
    expect(within(distribution).getAllByText('Unknown')).toHaveLength(3);
    expect(within(distribution).queryByText('99.60%')).toBeNull();
  });
  it('filters the dataset list and matrix without inventing an empty registry',async()=>{
    open();await screen.findByRole('region',{name:'Application datasets'});
    await userEvent.type(screen.getByRole('searchbox',{name:'Find cache dataset'}),'no-match');
    expect(screen.getByText('No datasets match this search.')).toBeTruthy();
    expect(screen.getByRole('region',{name:'Application worker storage'})).toBeTruthy();
  });
  it('shows explicit eviction events and reduced current coverage',async()=>{
    open('/cache?scenario=eviction');const history=await screen.findByRole('region',{name:'Cache eviction history'});
    expect(within(history).getByText('Synthetic quota-pressure eviction')).toBeTruthy();expect(within(history).getByText('500.00 MB')).toBeTruthy();
    const matrix=screen.getByRole('region',{name:'Dataset locality matrix'});
    expect(within(matrix).getByRole('link',{name:'Inspect demo-502 on pi02'}).textContent).toContain('0.00 MB');
  });
  it('deduplicates logical worker storage and leaves physical allocation unavailable',async()=>{
    open();const workers=await screen.findByRole('region',{name:'Application worker storage'});
    expect(within(workers).getAllByText('506.00 MB / 2000.00 MB')).toHaveLength(2);
    expect(within(workers).getAllByText('Not measured')).toHaveLength(3);
    expect(within(workers).getByText('80.00%')).toBeTruthy();
  });
  it('keeps FS-Cache independent when the application registry is unavailable',async()=>{
    open('/cache?scenario=registry_unavailable');await screen.findByRole('heading',{name:'Cache registry unavailable'});
    expect(screen.queryByRole('region',{name:'Dataset locality matrix'})).toBeNull();
    await userEvent.click(screen.getByRole('tab',{name:'Linux FS-Cache Statistics'}));
    const fs=await screen.findByRole('tabpanel',{name:'Linux FS-Cache Statistics'});
    expect(within(fs).getByRole('article',{name:'pi01 FS-Cache reads'}).textContent).toContain('4200');
    expect(within(fs).getByRole('region',{name:'pi02 FS-Cache'}).textContent).toContain('Disabled');
    expect(within(fs).getByRole('region',{name:'pi03 FS-Cache'}).textContent).toContain('Statistics unavailable');
    expect(within(fs).getAllByText('—')).toHaveLength(5);
    expect(within(fs).queryByText('82.35%')).toBeNull(); // rd/(rd+wr) is NOT a hit ratio.
  });
  it('refreshes backend fixtures and switches scenarios',async()=>{
    open();await screen.findByRole('region',{name:'Application datasets'});
    await userEvent.click(screen.getByRole('button',{name:/Refresh cache/}));await screen.findByRole('region',{name:'Application datasets'});
    expect(fetchMock.mock.calls.filter(([url])=>String(url).includes('/admin/cache?'))).toHaveLength(2);
    await userEvent.selectOptions(screen.getByRole('combobox',{name:'Cache scenario'}),'stale_inventory');
    await waitFor(()=>expect(within(screen.getByRole('region',{name:'Application worker storage'})).getByText('Stale inventory')).toBeTruthy());
  });
  it('renders loading, request error and retry states',async()=>{
    fail=true;open();await screen.findByText('Cache snapshot request failed');
    expect(screen.queryByRole('region',{name:'Application datasets'})).toBeNull();
    fail=false;await userEvent.click(screen.getByRole('button',{name:'Try again'}));await screen.findByRole('region',{name:'Application datasets'});
  });
  it('shows pending requests without placeholder measurements',async()=>{
    hold=true;open();await screen.findByText('Loading cache registry evidence…');
    expect(screen.queryByRole('region',{name:'Application worker storage'})).toBeNull();
  });
  it('rejects mismatched detail snapshots and unknown dataset IDs',async()=>{
    mismatch=true;open('/cache/datasets/demo-502');await screen.findByText('Cache detail and registry snapshot differ. Refresh to retry.');
    expect(screen.queryByRole('region',{name:'File and chunk coverage'})).toBeNull();
  });
  it('renders unknown dataset errors honestly',async()=>{
    open('/cache/datasets/bad-id');await screen.findByText('Dataset not found in this cache replay.');
    expect(screen.queryByRole('region',{name:'File and chunk coverage'})).toBeNull();
  });
});

describe('cache units and provenance guards',()=>{
  it('uses decimal MB, preserves missing values and rejects additive layer totals',()=>{
    expect(cacheBytes(502000000)).toBe('502.00 MB');expect(cacheBytes(null)).toBe('—');expect(cachePercent(null)).toBe('—');
    const wrong=structuredClone(fixtures.distribution.snapshot);Object.assign(wrong,{cross_layer_total_bytes:999});expect(()=>assertCacheSnapshot(wrong)).toThrow();
    const mixed=structuredClone(fixtures.distribution.snapshot);Object.assign(mixed.application,{origin:'actual'});expect(()=>assertCacheSnapshot(mixed)).toThrow();
  });
});

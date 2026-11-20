import { useEffect,useState } from 'react';
import { requestJson } from '../api';
import { useDemoSession } from '../dashboard/DemoSession';
import { assertCacheDataset,assertCacheSnapshot,type CacheDetail,type CacheScenario,type CacheSnapshot } from './types';
export function useCache(scenario:CacheScenario,dataset:string|undefined){
  const {principal}=useDemoSession();const [revision,setRevision]=useState(0);
  const [state,setState]=useState<{loading:boolean;error?:string;data?:CacheSnapshot;detail?:CacheDetail}>({loading:true});
  useEffect(()=>{
    if(principal?.role!=='admin')return;
    const controller=new AbortController();let active=true;
    const timer=window.setTimeout(()=>controller.abort(),5000);setState({loading:true});
    async function load(){
      const query=new URLSearchParams({scenario});
      const data=await requestJson<CacheSnapshot>('/admin/cache?'+query,controller.signal);assertCacheSnapshot(data);
      let detail:CacheDetail|undefined;
      if(dataset&&data.application.registry_status==='available'){
        query.set('at',data.snapshot_at);
        detail=await requestJson<CacheDetail>('/admin/cache/datasets/'+encodeURIComponent(dataset)+'?'+query,controller.signal);
        if(detail.schema_version!==1||detail.origin!=='simulated'||detail.source_id!=='demo-cache-v1'||detail.snapshot_at!==data.snapshot_at||detail.scenario!==data.scenario||detail.dataset.id!==dataset)throw new Error('Cache detail and registry snapshot differ. Refresh to retry.');
        assertCacheDataset(detail.dataset);
      }
      if(active)setState({loading:false,data,detail});
    }
    void load().catch(error=>{if(active)setState({loading:false,error:controller.signal.aborted?'Cache demo request timed out.':error.message});}).finally(()=>window.clearTimeout(timer));
    return()=>{active=false;controller.abort();window.clearTimeout(timer);};
  },[scenario,dataset,revision,principal?.id]);
  return {...state,refresh:()=>setRevision(value=>value+1)};
}

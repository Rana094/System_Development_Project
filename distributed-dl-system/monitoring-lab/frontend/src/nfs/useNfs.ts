import { useEffect, useState } from 'react';
import { requestJson } from '../api';
import { useDemoSession } from '../dashboard/DemoSession';
import { ranges, type Range } from '../dashboard/types';
import { nfsChartSeries, nfsMetrics, type NfsHistory, type NfsSnapshot, type Scenario } from './types';

export function useNfs(scenario:Scenario,range:Range,worker:string,mount:string,mountState:string) {
  const {principal}=useDemoSession();
  const [revision,setRevision]=useState(0);
  const [state,setState]=useState<{loading:boolean;error?:string;data?:NfsSnapshot;history?:NfsHistory}>({loading:true});
  useEffect(()=>{
    if (principal?.role!=='admin') return;
    const controller=new AbortController();let active=true;
    const timer=window.setTimeout(()=>controller.abort(),5000);
    setState({loading:true});
    async function load() {
      const window=ranges[range];
      const query=new URLSearchParams({scenario,step_seconds:String(window.step)});
      if(worker)query.set('worker_id',worker);
      if(mount)query.set('mount_id',mount);
      if(mountState)query.set('state',mountState);
      const data=await requestJson<NfsSnapshot>('/admin/nfs?'+query,controller.signal);
      if(data.schema_version!==1 || data.origin!=='simulated' || data.source_id!=='demo-nfs-v1')throw new Error('Unsupported NFS snapshot.');
      query.set('to',data.snapshot_at);
      query.set('from',new Date(Date.parse(data.snapshot_at)-window.seconds*1000).toISOString());
      const history=await requestJson<NfsHistory>('/admin/nfs/history?'+query,controller.signal);
      for(const name of Object.keys(nfsMetrics) as (keyof typeof nfsMetrics)[])nfsChartSeries(history,name);
      if(history.snapshot_at!==data.snapshot_at || JSON.stringify(history.mount_ids)!==JSON.stringify(data.mounts.map(item=>item.mount_id)))
        throw new Error('NFS snapshot and history scopes differ. Refresh to retry.');
      if(active)setState({loading:false,data,history});
    }
    void load().catch(error=>{if(active)setState({loading:false,error:controller.signal.aborted?'NFS demo request timed out.':error.message});})
      .finally(()=>window.clearTimeout(timer));
    return()=>{active=false;controller.abort();window.clearTimeout(timer);};
  },[scenario,range,worker,mount,mountState,revision,principal?.id]);
  return {...state,refresh:()=>setRevision(value=>value+1)};
}

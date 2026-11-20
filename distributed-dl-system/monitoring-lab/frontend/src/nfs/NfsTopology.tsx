import type { NfsSnapshot } from './types';
import { StateBadge } from '../dashboard/MetricCard';

export function NfsTopology({data,selectWorker,selectMount}:{data:NfsSnapshot;selectWorker:(id:string)=>void;selectMount:(id:string)=>void}) {
  return <section className="card nfs-topology" aria-label="NFS topology">
    <div className="section-heading"><h2>NFS topology</h2><span className="simulation-label">CLIENT-SIDE REPLAY</span></div>
    <p className="scope-note">Select a client or mount to filter measurements. Connections show selected mounts; this is not network discovery.</p>
    <div className="topology-server"><span className="topology-role">SERVER · METADATA ONLY</span><strong>{data.server.name}</strong>
      <span>{data.server.exports.map(item=>`${item.path} (${item.access})`).join(' · ')}</span><small>Server counters not measured. Client observations do not prove server reachability.</small></div>
    <div className="topology-clients">{data.topology.clients.map(client=><div className="topology-client" key={client.id}>
      <button className="topology-client-button" onClick={()=>selectWorker(client.id)} aria-label={`Filter NFS client ${client.id}`}><span className="topology-role">CLIENT</span><strong>{client.id}</strong></button>
      {data.topology.edges.filter(edge=>edge.client_id===client.id).map(edge=><button key={edge.mount_id} className="topology-mount" onClick={()=>selectMount(edge.mount_id)} aria-label={`Select mount ${edge.mount_id}`}>
        <span>{edge.export} · {edge.access}</span><StateBadge state={edge.state==='unavailable'?'unavailable':edge.health}/></button>)}
      {!data.topology.edges.some(edge=>edge.client_id===client.id)&&<p className="scope-note">No selected mounts</p>}
    </div>)}</div>
  </section>;
}

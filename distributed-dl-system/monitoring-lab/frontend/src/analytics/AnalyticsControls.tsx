import { analyticsScenarios,type AnalyticsScenario } from './types';
export function AnalyticsControls({scenario,setScenario,loading,refresh}:{scenario:AnalyticsScenario;setScenario:(id:string)=>void;loading:boolean;refresh:()=>void}){
  return <><div className="analytics-controls"><label>Demo scenario<select aria-label="Analytics scenario" value={scenario} onChange={event=>setScenario(event.target.value)}>{Object.entries(analyticsScenarios).map(([id,label])=><option value={id} key={id}>{label}</option>)}</select></label><button className="button" disabled={loading} onClick={refresh}>↻ Refresh analytics</button></div>
    <p className="scope-note">Simulated training and recorded-decision fixtures. No real job, checkpoint, log, worker or scheduler was accessed. Resource/cache replays on other pages are independent.</p></>;
}

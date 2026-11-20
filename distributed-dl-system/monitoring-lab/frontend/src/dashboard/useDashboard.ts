import { useEffect, useState } from 'react';
import { requestJson } from '../api';
import { useDemoSession } from './DemoSession';
import { ranges, type History, type Inspector, type Overview, type Range } from './types';

export type DashboardData = {overview: Overview; inspector?: Inspector; histories: History[]};

export function useDashboard(range: Range, worker?: string) {
  const {principal} = useDemoSession();
  const [revision, setRevision] = useState(0);
  const [automatic, setAutomatic] = useState(false);
  const [state, setState] = useState<{data?: DashboardData; loading: boolean; error?: string}>({loading: true});
  useEffect(() => {
    if (!automatic) return;
    const timer = window.setInterval(() => {if (!document.hidden) setRevision(value => value + 1);}, 15000);
    return () => window.clearInterval(timer);
  }, [automatic]);
  useEffect(() => {
    if (!principal) return;
    const controller = new AbortController();
    let active = true;
    const timer = window.setTimeout(() => controller.abort(), 5000);
    setState({loading: true});
    async function load() {
      const overview = await requestJson<Overview>('/overview', controller.signal);
      const at = overview.snapshot_at;
      const windowRange = ranges[range];
      const start = new Date(new Date(at).getTime() - windowRange.seconds * 1000).toISOString();
      const scope = worker ? 'node' : 'cluster';
      const names = ['cpu.utilization', 'memory.utilization', 'network.rx_rate', 'network.tx_rate'];
      const histories = await Promise.all(names.map(name => requestJson<History>('/metrics/history?' + new URLSearchParams({
        name: `${scope}.${name}`, scope, entity_id: worker || 'cluster', from: start, to: at,
        step_seconds: String(windowRange.step), source_id: 'demo-v1', origin: 'simulated',
      }), controller.signal)));
      const inspector = worker ? await requestJson<Inspector>(`/nodes/${encodeURIComponent(worker)}?` + new URLSearchParams({at}), controller.signal) : undefined;
      if (active) setState({loading: false, data: {overview, histories, inspector}});
    }
    void load().catch(error => { if (active) setState({loading: false, error: controller.signal.aborted ? 'The demo request timed out. Try refreshing.' : error.message}); })
      .finally(() => window.clearTimeout(timer));
    return () => { active = false; controller.abort(); window.clearTimeout(timer); };
  }, [range, worker, revision, principal?.id]);
  return {...state, refresh: () => setRevision(value => value + 1), automatic, setAutomatic};
}

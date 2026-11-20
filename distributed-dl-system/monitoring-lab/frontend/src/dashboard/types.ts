export type Metric = {
  name: string; kind: string; unit: string; value: number | null; scope: string; entity_id: string;
  origin: 'simulated'; calculation: 'observed' | 'derived'; status: 'fresh' | 'stale' | 'unavailable' | 'error';
  observed_at: string | null; collected_at: string; sample_at?: string; age_seconds: number | null;
  source: {id: string; adapter: string}; quality_flags: string[];
};
export type Worker = {
  id: string; model: string; architecture: string; cpu_cores: number; memory_bytes: number;
  state: 'online' | 'stale' | 'offline'; allocation_state: string; last_seen_at: string;
  snapshot_at: string; origin: 'simulated'; metrics: Record<string, Metric>;
};
export type Job = {id: string; name: string; owner: string; state: string; node_id: string | null; origin: 'simulated'};
export type Event = {id: string; node_id: string; message: string; level: string; observed_at: string; origin: 'simulated'};
export type Overview = {
  snapshot_at: string; origin: 'simulated'; nodes: Worker[];
  summary: {configured_workers: number; online_workers: number; offline_workers: number; stale_workers: number;
    fresh_workers: number; running_jobs: number; queued_jobs: number; job_scope: 'cluster' | 'own'; metrics: Record<string, Metric>};
  recent_events: Event[]; jobs: Job[];
};
type DetailRecord = {origin: 'simulated'; status: string; observed_at: string; demo_only: boolean};
export type Inspector = {
  node: Worker; snapshot_at: string; origin: 'simulated'; detail_state: string; restricted_sections: string[];
  processes: (DetailRecord & {pid: number; name: string; cpu_percent: number; memory_bytes: number})[] | null;
  storage: (DetailRecord & {filesystem: string; mount: string; total_bytes: number; free_bytes: number})[] | null;
  nfs_mounts: (DetailRecord & {mount: string; state: string; protocol: string; options: string; io_status: string})[] | null;
  logs: (DetailRecord & {id: string; level: string; message: string})[] | null;
  jobs: Job[]; job_scope: string;
};
export type History = {items: Metric[]; name: string; scope: string; entity_id: string; from: string; to: string; step_seconds: number; origin: 'simulated'};
export type Principal = {id: string; role: 'student' | 'admin'; owner: string; name: string};
export type SessionInfo = {principal: Principal | null; csrf: string | null; demo_identities?: Principal[]};
export const ranges = {'15m': {label: 'Last 15 minutes', seconds: 900, step: 15},
  '1h': {label: 'Last hour', seconds: 3600, step: 30}, '6h': {label: 'Last 6 hours', seconds: 21600, step: 120},
  '24h': {label: 'Last 24 hours', seconds: 86400, step: 300}} as const;
export type Range = keyof typeof ranges;

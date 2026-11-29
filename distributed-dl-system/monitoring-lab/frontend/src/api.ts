export type Mode = 'demo' | 'live' | 'hybrid';
export type Capabilities = {
  mode: Mode;
  phase: number;
  features: { health: boolean; capabilities: boolean; page_shell: boolean;
    authentication: boolean; metrics: boolean; history: boolean; collectors: boolean;
    live_sources: boolean; power_control: boolean; demo_dashboards?: boolean; nfs_dashboard?: boolean; cache_explorer?: boolean; job_analytics?: boolean; scheduler_decisions?: boolean; experiments?: boolean; reports?: boolean; recovery_ui?: boolean; alert_ui?: boolean; application_adapters?: boolean; application_sources_configured?: boolean; live_monitoring?: boolean };
};

export async function getCapabilities(signal: AbortSignal): Promise<Capabilities> {
  const response = await fetch('/api/monitoring/v1/capabilities', { signal, credentials: 'same-origin' });
  if (!response.ok) throw new Error('The monitoring service could not be reached.');
  const payload = await response.json();
  if (payload.api_version !== '1' || !['demo', 'live', 'hybrid'].includes(payload.data?.mode)
      || payload.mode !== payload.data.mode || ![1, 2, 3, 4, 5, 6, 7, 8, 9, 10].includes(payload.data.phase)
      || typeof payload.data.features?.collectors !== 'boolean' || typeof payload.data.features?.live_sources !== 'boolean'
      || (payload.data.mode === 'demo' && (payload.data.features.collectors || payload.data.features.live_sources))) {
    throw new Error('The monitoring service returned an unsupported response.');
  }
  return payload.data as Capabilities;
}

export async function requestJson<T>(path: string, signal?: AbortSignal, options: RequestInit = {}): Promise<T> {
  const response = await fetch('/api/monitoring/v1' + path, {credentials: 'same-origin', ...options, signal});
  let payload;
  try { payload = await response.json(); }
  catch { throw new Error('The monitoring service returned an invalid response.'); }
  if (!response.ok) throw new Error(payload.error?.message || 'The monitoring request failed.');
  if (payload.api_version !== '1' || !['demo','hybrid'].includes(payload.mode) || payload.data == null)
    throw new Error('Expected a version1 demo or explicitly separated hybrid response.');
  return payload.data as T;
}

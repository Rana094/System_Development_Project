import type { Metric } from './types';

export function formatValue(value: number | null | undefined, unit = ''): string {
  if (value == null || !Number.isFinite(value)) return '—';
  if (unit === 'bytes') return (value / 1024**3).toFixed(2) + ' GiB';
  if (unit === 'bits/second') return (value / 1e6).toFixed(2) + ' Mbps';
  if (unit === 'bytes/second') return (value / 1024**2).toFixed(2) + ' MiB/s';
  if (unit === 'seconds') return (value * 1000).toFixed(2) + ' ms';
  if (unit === 'operations/second') return value.toFixed(2) + ' ops/s';
  if (unit === 'retransmissions/second') return value.toFixed(3) + ' retries/s';
  if (unit === 'percent') return value.toFixed(1) + '%';
  if (unit === 'samples/second') return value.toFixed(2) + ' samples/s';
  if (unit === 'dimensionless') return value.toFixed(4);
  if (unit === 'Celsius') return value.toFixed(1) + ' °C';
  return String(value) + (unit ? ' ' + unit : '');
}

export function displayUnit(unit: string): string {
  return ({'bits/second':'Mbps','bytes/second':'MiB/s',seconds:'ms',
    'operations/second':'ops/s','retransmissions/second':'retries/s','samples/second':'samples/s'} as Record<string,string>)[unit] || unit;
}

export function displayMagnitude(value: number, unit: string): number {
  return unit === 'bytes/second' ? value/1024**2 : unit === 'bits/second' ? value/1e6 : unit === 'seconds' ? value*1000 : value;
}

export function MetricCard({label, metric, value, detail, hint}: {
  label: string; metric?: Metric; value?: number; detail?: string; hint?: string;
}) {
  const help = hint || (metric ? `${metric.name} · ${metric.unit}. Simulated. ${metric.observed_at ? 'Observed '+metric.observed_at : 'No observation'}. ${metric.status}.` : 'A backend-derived synthetic demo count.');
  return <article className="card metric-card" aria-label={label}>
    <div className="metric-label">{label}<span className="metric-help" tabIndex={0} title={help} aria-label={help}>ⓘ</span></div>
    <strong className="metric-value">{metric ? formatValue(metric.value, metric.unit) : value ?? '—'}</strong>
    <div className="metric-detail">{detail || (metric?.status === 'unavailable' ? 'Unavailable · no measurement' : metric?.status === 'stale' ? `Stale · last observation ${metric.age_seconds}s ago` : 'Simulated observation')}</div>
  </article>;
}

export function StateBadge({state}: {state: string}) {
  return <span className={`worker-state state-${state}`}>{state === 'stale' ? 'Online · stale' : (state[0].toUpperCase() + state.slice(1)).replaceAll('_',' ')}</span>;
}

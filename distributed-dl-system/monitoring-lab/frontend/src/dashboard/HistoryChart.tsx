import { useState } from 'react';
import { displayMagnitude, displayUnit, formatValue } from './MetricCard';
import type { History, Metric } from './types';

export function linePath(items: Metric[], maximum: number): string {
  let drawing = false;
  return items.map((item, index) => {
    if (item.value == null || !Number.isFinite(item.value)) {drawing = false; return '';}
    const x = 42 + index / Math.max(1, items.length - 1) * 570;
    const y = 156 - item.value / maximum * 130;
    const segment = `${drawing ? 'L' : 'M'}${x.toFixed(2)},${y.toFixed(2)}`;
    drawing = true; return segment;
  }).join(' ');
}

export function chartMaximum(series: History[], unit: string): number {
  if (unit === 'percent') return 100;
  const maximum = Math.max(0, ...series.flatMap(history => history.items.map(item => item.value ?? 0)));
  if (maximum > 0) return maximum * 1.15;
  return unit === 'bytes/second' ? 1024**2 : unit === 'bits/second' ? 1e6 : unit === 'seconds' ? .001 : 1;
}

export function HistoryChart({title, series, labels}: {title: string; series: History[]; labels: string[]}) {
  const [tableOpen,setTableOpen]=useState(false);
  const [point, setPoint] = useState<number | null>(null);
  const unit = series[0]?.items[0]?.unit || 'percent';
  const maximum = chartMaximum(series, unit);
  const items = series[0]?.items || [];
  const selected = point == null ? null : items[point];
  return <section className="card history-chart" aria-label={title}>
    <div className="chart-heading"><h2>{title}</h2><div className="chart-legend">{labels.map((label, index) => <span key={label} className={`series-${index}`}><i />{label}</span>)}</div></div>
    <p className="chart-note">Simulated · {displayUnit(unit)} · gaps mean unavailable observations</p>
    {items.length ? <><svg className="chart-svg" viewBox="0 0 640 190" role="img" aria-label={`${title}; simulated ${unit}; missing values are gaps`}>
      {[0, .5, 1].map(tick => <g key={tick}><line x1="42" x2="612" y1={156-tick*130} y2={156-tick*130} className="chart-gridline" /><text x="36" y={160-tick*130} textAnchor="end">{displayMagnitude(maximum*tick,unit).toFixed(unit === 'percent' ? 0 : 1)}</text></g>)}
      {series.map((history, seriesIndex) => <g key={history.name} className={`series-${seriesIndex}`}>
        <path d={linePath(history.items, maximum)} className="chart-line" />
        {history.items.map((item, index) => item.value == null ? null : <circle key={item.sample_at} cx={42 + index / Math.max(1, history.items.length - 1) * 570} cy={156-item.value/maximum*130}
          r="3" className="chart-point" onMouseEnter={() => setPoint(index)} onMouseLeave={() => setPoint(null)}>
          <title>{labels[seriesIndex]}: {formatValue(item.value, item.unit)} · {item.sample_at} · simulated</title>
        </circle>)}
      </g>)}
      <text x="42" y="182">{new Date(series[0].from).toISOString().slice(11,16)} UTC</text>
      <text x="612" y="182" textAnchor="end">{new Date(series[0].to).toISOString().slice(11,16)} UTC</text>
    </svg><div className="chart-tooltip" role="status">{selected ? <>{selected.sample_at} · {series.map((history, index) => `${labels[index]} ${formatValue(history.items[point!]?.value, unit)}`).join(' · ')} · simulated</> : 'Hover a point or use the sample slider to inspect values and units.'}</div>
      <input className="chart-slider" type="range" aria-label={`Inspect ${title} sample`} min="0" max={items.length-1} value={point ?? items.length-1} onChange={event => setPoint(Number(event.target.value))} />
      <details className="chart-table" onToggle={event=>setTableOpen(event.currentTarget.open)}><summary>View accessible data table</summary>{tableOpen && <div className="table-wrap"><table><thead><tr><th>Time (UTC)</th>{labels.map(label => <th key={label}>{label} ({displayUnit(unit)})</th>)}</tr></thead><tbody>
        {items.map((item, index) => <tr key={item.sample_at}><td>{item.sample_at}</td>{series.map(history => <td key={history.name}>{formatValue(history.items[index]?.value, unit)}</td>)}</tr>)}
      </tbody></table></div>}</details></> : <p className="empty-data">No historical observations in this range.</p>}
  </section>;
}

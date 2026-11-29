import type { Page } from '../routes';

export function PlaceholderPage({ page }: { page: Page }) {
  return <>
    <div className="page-heading"><div><p className="eyebrow">{page.section}</p><h1>{page.title}</h1><p>{page.description}</p></div>
      <span className="phase-tag">Phase 1 · Foundation</span></div>
    <section className="card placeholder" aria-label={`${page.title} implementation status`}>
      <div className="empty-mark" aria-hidden="true">{page.icon}</div>
      <span className="status-tag">Planned feature</span>
      <h2>Not implemented yet</h2>
      <p>This page is part of the standalone foundation. Its data and feature controls will be added in a later phase.</p>
      <div className="empty-note"><span aria-hidden="true">○</span> No metrics or feature controls are available on this page.</div>
    </section>
    <div className="foundation-grid">
      <section className="card information"><span className="mini-label">INDEPENDENT WORKSPACE</span><h3>One local application</h3><p>The interface and monitoring API run together. The original DL Cluster website remains separate.</p></section>
      <section className="card information"><span className="mini-label">CLEAR DATA ORIGINS</span><h3>Built for honest observations</h3><p>Future simulated and actual metrics will be labeled separately. No sample measurements are shown here.</p></section>
      <section className="card information"><span className="mini-label">OBSERVATION ONLY</span><h3>A view into your system</h3><p>Monitoring will read approved sources. Job execution, cache management and device control stay with the existing system.</p></section>
    </div>
  </>;
}

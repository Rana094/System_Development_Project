import { useEffect, useState } from 'react';
import { Link, NavLink, Route, Routes, useLocation } from 'react-router-dom';
import { getCapabilities, type Capabilities } from './api';
import { ErrorState, LoadingState } from './components/Feedback';
import { PlaceholderPage } from './components/PlaceholderPage';
import { pages } from './routes';
import { DemoSession } from './dashboard/DemoSession';
import { Dashboard } from './dashboard/Dashboards';
import { NfsPage } from './nfs/NfsPage';
import { CachePage } from './cache/CachePage';
import { JobsPage } from './analytics/JobsPage';
import { SchedulerPage } from './analytics/SchedulerPage';
import { ExperimentsPage } from './research/ExperimentsPage';
import { ReportsPage } from './research/ReportsPage';
import { LiveWorkspace } from './live/LiveWorkspace';
import { RecoveryPage } from './operations/RecoveryPage';
import { AlertsPage } from './operations/AlertsPage';

export function App() {
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [capabilities, setCapabilities] = useState<Capabilities | null>(null);
  const [error, setError] = useState('');
  const [attempt, setAttempt] = useState(0);
  const location = useLocation();
  const current = pages.find(page => page.path === location.pathname) || (location.pathname.startsWith('/nodes/') ? pages[1] : location.pathname.startsWith('/cache/datasets/') ? pages[6] : location.pathname.startsWith('/jobs/') ? pages[2] : undefined);
  const dashboards = capabilities != null && capabilities.mode !== 'live' && capabilities.features.demo_dashboards === true;

  const operationsView=capabilities && ((['/recovery','/power'].includes(location.pathname)&&capabilities.features.recovery_ui)||(location.pathname==='/alerts'&&capabilities.features.alert_ui));
  const liveView=capabilities?.features.live_monitoring && (location.pathname==='/live' || capabilities.mode==='live' && (['/','/nodes','/nfs'].includes(location.pathname)||location.pathname.startsWith('/nodes/')));

  useEffect(() => {
    const controller = new AbortController();
    let active = true;
    let timedOut = false;
    setCapabilities(null); setError('');
    const timer = window.setTimeout(() => { timedOut = true; controller.abort(); }, 5000);
    getCapabilities(controller.signal).then(data => { if (active) setCapabilities(data); })
      .catch((failure: Error) => {
        if (active && (!controller.signal.aborted || timedOut)) setError(timedOut ? 'The monitoring service took too long to respond.' : failure.message);
      }).finally(() => window.clearTimeout(timer));
    return () => { active = false; controller.abort(); window.clearTimeout(timer); };
  }, [attempt]);

  useEffect(() => { document.title = `${current?.title || 'Page not found'} · Monitoring Lab`; setMobileOpen(false); }, [current, location.pathname]);
  useEffect(() => {
    const close = (event: KeyboardEvent) => { if (event.key === 'Escape') setMobileOpen(false); };
    window.addEventListener('keydown', close);
    return () => window.removeEventListener('keydown', close);
  }, []);

  return <div className={`app-shell${collapsed ? ' nav-collapsed' : ''}${mobileOpen ? ' mobile-open' : ''}`}>
    <a className="skip-link" href="#main-content">Skip to content</a>
    {mobileOpen && <button className="nav-backdrop" aria-label="Close navigation" onClick={() => setMobileOpen(false)} />}
    <aside className="sidebar" id="navigation">
      <Link className="brand" to="/" aria-label="DL Cluster Monitoring Lab"><span className="brand-mark" aria-hidden="true">◈</span>
        <span className="brand-label">DL Cluster<small>MONITORING LAB</small></span></Link>
      <div className="sidebar-body"><nav aria-label="Main navigation">
        {['Workspace', 'Infrastructure'].map(section => <div className="nav-group" key={section}>
          <p className="nav-caption">{section}</p>
          {pages.filter(page => page.section === section).map(page => <NavLink end={!['/nodes','/cache','/jobs'].includes(page.path)} to={page.path} key={page.path} title={page.title} aria-label={page.title}>
            <span className="nav-icon" aria-hidden="true">{page.icon}</span><span className="nav-label">{page.title}</span>
          </NavLink>)}
        </div>)}
      </nav></div>
      <div className="sidebar-bottom"><div className="workspace-note"><span className="note-symbol" aria-hidden="true">◇</span><div><strong>Standalone by design</strong><p>Your cluster stays independent.</p></div></div>
        <button className="collapse-button" aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'} aria-expanded={!collapsed} aria-controls="navigation" onClick={() => setCollapsed(!collapsed)}>
          <span aria-hidden="true">{collapsed ? '→' : '←'}</span><span className="nav-label">Collapse sidebar</span></button></div>
    </aside>
    <div className="workspace"><header className="topbar"><div className="breadcrumb">
      <button className="menu-button" aria-label={mobileOpen ? 'Close menu' : 'Open navigation'} aria-controls="navigation" aria-expanded={mobileOpen} onClick={() => setMobileOpen(!mobileOpen)}>☰</button>
      <span>Monitoring Lab</span><span className="breadcrumb-divider" aria-hidden="true">/</span><strong>{current?.title || 'Page not found'}</strong></div>
      <div className="header-status"><span className={`mode-indicator ${capabilities?.mode || 'unknown'}`} role="status">
        <span className="mode-dot" aria-hidden="true" />{capabilities ? `${capabilities.mode === 'demo' ? 'Demo' : capabilities.mode==='hybrid'?'Hybrid':'Live'} mode` : error ? 'Mode unavailable' : 'Checking mode'}</span>
        <span className="local-label">Local workspace</span></div></header>
      <main id="main-content" tabIndex={-1}>
        {!capabilities && !error && <LoadingState />}
        {error && <ErrorState message={error} onRetry={() => setAttempt(attempt + 1)} />}
        {capabilities && <div className="mode-notice"><span className="notice-icon" aria-hidden="true">i</span><div><strong>{capabilities.mode === 'demo' ? 'Demo workspace' : capabilities.mode==='hybrid'?'Hybrid configuration':'Live configuration'} · {liveView?'Read-only node/NFS sources':operationsView?'Recovery and alerts · demo only':dashboards ? 'Synthetic cluster replay' : 'Foundation only'}</strong>
          <span>{operationsView?'Recovery actions and alert evaluation are SIMULATED and available only in demo mode. All real power controls remain disabled.':liveView?'Actual-source workspace; explicit monitoring authorization required. No failed source is replaced with demo data.':dashboards ? 'Dashboard replays are simulated. Imported experiment inputs are user-reported and unverified. This view uses no actual worker measurements.' : capabilities.features.collectors ? 'Node/NFS polling is configured. This feature page has no implemented data view.' : 'No live sources are configured. This feature page has no implemented data view.'}</span></div><span className="notice-label">ISOLATED</span></div>}
        {liveView ? <LiveWorkspace mode={capabilities!.mode}/> : dashboards ? <DemoSession><Routes>{pages.map(page => <Route key={page.path} path={page.path} element={['/recovery','/power'].includes(page.path) && capabilities.features.recovery_ui ? <RecoveryPage mode={capabilities.mode}/> : page.path==='/alerts' && capabilities.features.alert_ui ? <AlertsPage mode={capabilities.mode}/> : page.path === '/' ? <Dashboard /> : page.path === '/nodes' ? <Dashboard nodeView /> : page.path === '/nfs' && capabilities.features.nfs_dashboard ? <NfsPage /> : page.path === '/cache' && capabilities.features.cache_explorer ? <CachePage /> : page.path === '/jobs' && capabilities.features.job_analytics ? <JobsPage /> : page.path === '/experiments' && capabilities.features.experiments ? <ExperimentsPage /> : page.path === '/reports' && capabilities.features.reports ? <ReportsPage /> : page.path === '/scheduler' && capabilities.features.scheduler_decisions ? <SchedulerPage /> : <PlaceholderPage page={page} />} />)}
          {capabilities.features.job_analytics && <Route path="/jobs/:jobId" element={<JobsPage />} />}
          {capabilities.features.cache_explorer && <Route path="/cache/datasets/:dataset" element={<CachePage />} />}
          <Route path="/nodes/:worker" element={<Dashboard nodeView />} />
          <Route path="*" element={<section className="card not-found"><p className="eyebrow">404</p><h1>Page not found</h1><p>This route is not part of Monitoring Lab.</p><Link className="button" to="/">Back to overview</Link></section>} />
        </Routes></DemoSession> : <Routes>{pages.map(page => <Route key={page.path} path={page.path} element={['/recovery','/power'].includes(page.path) && capabilities?.features.recovery_ui ? <RecoveryPage mode={capabilities!.mode}/> : page.path==='/alerts' && capabilities?.features.alert_ui ? <AlertsPage mode={capabilities!.mode}/> : <PlaceholderPage page={page} />} />)}
          <Route path="*" element={<section className="card not-found"><p className="eyebrow">404</p><h1>Page not found</h1><p>This route is not part of Monitoring Lab.</p><Link className="button" to="/">Back to overview</Link></section>} />
        </Routes>}
        <footer className="page-footer"><span>DL Cluster <span aria-hidden="true">·</span> Monitoring Lab</span><span>Independent monitoring foundation</span></footer>
      </main>
    </div>
  </div>;
}

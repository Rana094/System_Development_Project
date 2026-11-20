import { createContext, useContext, useEffect, useState, type ReactNode } from 'react';
import { requestJson } from '../api';
import { ErrorState, LoadingState } from '../components/Feedback';
import type { SessionInfo } from './types';

const Context = createContext<SessionInfo>({principal: null, csrf: null});
export const useDemoSession = () => useContext(Context);

export function DemoSession({children}: {children: ReactNode}) {
  const [session, setSession] = useState<SessionInfo | null>(null);
  const [error, setError] = useState('');
  const [retry, setRetry] = useState(0);
  const [changing, setChanging] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    let active = true;
    const timer = window.setTimeout(() => controller.abort(), 5000);
    setError('');
    requestJson<SessionInfo>('/auth/session', controller.signal).then(data => {
      if (active && !controller.signal.aborted) {
        if (!data.principal || !data.csrf) throw new Error('Demo session is unavailable.');
        setSession(data);
      }
    }).catch(error => { if (active) setError(controller.signal.aborted ? 'Demo session request timed out.' : error.message); })
      .finally(() => window.clearTimeout(timer));
    return () => { active = false; controller.abort(); window.clearTimeout(timer); };
  }, [retry]);

  async function changeIdentity(identity: string) {
    if (!session?.csrf) return;
    setChanging(true); setError('');
    const controller = new AbortController();
    const timer = window.setTimeout(() => controller.abort(), 5000);
    try {
      const next = await requestJson<SessionInfo>('/auth/login', controller.signal, {method: 'POST',
        headers: {'Content-Type': 'application/json', 'X-CSRF-Token': session.csrf}, body: JSON.stringify({identity})});
      setSession({...next, demo_identities: session.demo_identities});
    } catch (failure) { setError(failure instanceof Error ? failure.message : 'Demo identity change failed.'); }
    finally { window.clearTimeout(timer); setChanging(false); }
  }

  return <Context.Provider value={session || {principal: null, csrf: null}}>
    <div className="demo-access"><div><span className="simulation-label">SIMULATED WORKSPACE</span><span>Replay metrics · submitted experiments stay unverified</span></div>
      <label>Demo identity<select aria-label="Demo identity" disabled={!session || changing} value={session?.principal?.id || ''} onChange={event => void changeIdentity(event.target.value)}>
        {!session && <option value="">Initializing…</option>}
        {session?.demo_identities?.map(identity => <option key={identity.id} value={identity.id}>{identity.name}</option>)}
      </select></label></div>
    {error && <ErrorState message={error} onRetry={() => {setSession(null); setRetry(retry + 1);}} />}
    {!session && !error && <LoadingState message="Initializing the synthetic demo session…" />}
    {session && <div key={session.principal?.id}>{children}</div>}
  </Context.Provider>;
}

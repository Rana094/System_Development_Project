export function LoadingState({ message = 'Connecting to the monitoring service…' }: { message?: string }) {
  return <div className="feedback loading" role="status"><span className="spinner" aria-hidden="true" />{message}</div>;
}

export function ErrorState({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return <div className="feedback error" role="alert"><div><strong>Connection unavailable</strong><p>{message}</p></div>
    {onRetry && <button className="button quiet" onClick={onRetry}>Try again</button>}</div>;
}

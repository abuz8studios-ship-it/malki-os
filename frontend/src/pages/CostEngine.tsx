import { useEffect, useState } from 'react';
import { api } from '../lib/api';

export default function CostEngine() {
  const [snap, setSnap] = useState<any>(null);
  useEffect(() => {
    const t = setInterval(() => api('/api/cost').then(setSnap).catch(() => {}), 2000);
    api('/api/cost').then(setSnap);
    return () => clearInterval(t);
  }, []);
  if (!snap) return <div className="text-muted">Loading…</div>;
  return (
    <div className="grid grid-cols-2 gap-4">
      <div className="card p-5">
        <div className="text-xs text-muted">Today</div>
        <div className="text-3xl font-semibold">${snap.today_total_usd.toFixed(4)}</div>
        <div className="text-xs text-muted mt-1">Remaining: ${snap.budget_remaining_usd.toFixed(4)}</div>
      </div>
      <div className="card p-5">
        <div className="text-xs text-muted">Session</div>
        <div className="text-3xl font-semibold">${snap.session_total_usd.toFixed(4)}</div>
      </div>
      <div className="card p-5 col-span-2">
        <h3 className="font-semibold mb-3">By Model</h3>
        {Object.entries(snap.by_model || {}).map(([k, v]: any) => (
          <div key={k} className="flex justify-between py-1 border-b border-border text-sm">
            <span>{k}</span><span className="text-muted">${(v as number).toFixed(5)}</span>
          </div>
        ))}
      </div>
    </div>
  );
}

import { useEffect, useState } from 'react';
import { api } from '../lib/api';

export default function Settings() {
  const [models, setModels] = useState<any>({ models: [], routing: {} });
  const [budget, setBudget] = useState<number>(5);

  useEffect(() => { api('/api/models').then(setModels); }, []);

  const saveBudget = async () => {
    await api('/api/cost/budget', {
      method: 'POST',
      body: JSON.stringify({ daily_budget_usd: budget }),
    });
  };

  return (
    <div className="space-y-4">
      <div className="card p-5">
        <h3 className="font-semibold mb-3">Daily Budget (USD)</h3>
        <div className="flex gap-2">
          <input type="number" step="0.01" className="border border-border rounded-lg p-2"
                 value={budget} onChange={(e) => setBudget(parseFloat(e.target.value || '0'))} />
          <button className="btn-primary" onClick={saveBudget}>Save</button>
        </div>
      </div>
      <div className="card p-5">
        <h3 className="font-semibold mb-3">Models</h3>
        {models.models?.map((m: any) => (
          <div key={m.key} className="flex items-center justify-between py-2 border-b border-border text-sm">
            <div>
              <div className="font-medium">{m.key}</div>
              <div className="text-xs text-muted">${m.input_cost_per_m}/M in · ${m.output_cost_per_m}/M out</div>
            </div>
            <span className={`pill ${m.enabled ? 'text-success' : 'text-muted'}`}>
              {m.enabled ? 'enabled' : 'disabled'}
            </span>
          </div>
        ))}
      </div>
      <div className="card p-5">
        <h3 className="font-semibold mb-3">Routing</h3>
        {Object.entries(models.routing || {}).map(([k, v]: any) => (
          <div key={k} className="flex justify-between py-1 text-sm border-b border-border">
            <span>{k}</span><span className="text-muted">{v as string}</span>
          </div>
        ))}
      </div>
    </div>
  );
}

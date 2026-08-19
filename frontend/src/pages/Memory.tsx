import { useEffect, useState } from 'react';
import { api } from '../lib/api';

export default function Memory() {
  const [facts, setFacts] = useState<any[]>([]);
  const [q, setQ] = useState('');
  const [adding, setAdding] = useState({ category: '', key: '', value: '' });

  const refresh = () => {
    const url = q
      ? `/api/memory/facts?q=${encodeURIComponent(q)}`
      : '/api/memory/facts';
    api(url).then(setFacts);
  };
  useEffect(() => { refresh(); }, [q]);

  const addFact = async () => {
    if (!adding.category || !adding.key || !adding.value) return;
    await api('/api/memory/facts', {
      method: 'POST', body: JSON.stringify(adding)
    });
    setAdding({ category: '', key: '', value: '' });
    refresh();
  };

  return (
    <div className="grid grid-cols-3 gap-4">
      <div className="card p-5 col-span-2">
        <div className="flex items-center justify-between mb-3">
          <h3 className="font-semibold">L2 Facts</h3>
          <input
            className="border border-border rounded-lg px-3 py-1 text-sm"
            placeholder="Search…"
            value={q}
            onChange={(e) => setQ(e.target.value)}
          />
        </div>
        <div className="text-sm">
          {facts.length === 0 && <div className="text-muted">No facts yet.</div>}
          {facts.map((f) => (
            <div key={f.id} className="border-b border-border py-2 grid grid-cols-3 gap-2">
              <span className="pill">{f.category}</span>
              <span className="font-medium">{f.key}</span>
              <span className="text-muted truncate">{f.value}</span>
            </div>
          ))}
        </div>
      </div>
      <div className="card p-5">
        <h3 className="font-semibold mb-3">Add Fact</h3>
        <input className="border border-border rounded-lg p-2 text-sm w-full mb-2"
               placeholder="category" value={adding.category}
               onChange={(e) => setAdding({ ...adding, category: e.target.value })} />
        <input className="border border-border rounded-lg p-2 text-sm w-full mb-2"
               placeholder="key" value={adding.key}
               onChange={(e) => setAdding({ ...adding, key: e.target.value })} />
        <textarea className="border border-border rounded-lg p-2 text-sm w-full mb-2"
                  placeholder="value" value={adding.value}
                  onChange={(e) => setAdding({ ...adding, value: e.target.value })} />
        <button className="btn-primary w-full" onClick={addFact}>Add</button>
      </div>
    </div>
  );
}

import { useState } from 'react';
import { api } from '../lib/api';

export default function Messages() {
  const [q, setQ] = useState('');
  const [results, setResults] = useState<any[]>([]);

  const search = async () => {
    if (!q.trim()) return setResults([]);
    setResults(await api(`/api/messages?q=${encodeURIComponent(q)}`));
  };

  return (
    <div className="card p-5">
      <h3 className="font-semibold mb-3">L3 Messages — FTS5 Search</h3>
      <div className="flex gap-2 mb-4">
        <input
          className="flex-1 border border-border rounded-lg p-2 text-sm"
          placeholder="search every message ever sent…"
          value={q}
          onChange={(e) => setQ(e.target.value)}
          onKeyDown={(e) => e.key === 'Enter' && search()}
        />
        <button className="btn-primary" onClick={search}>Search</button>
      </div>
      {results.length === 0 && <div className="text-muted text-sm">No results.</div>}
      {results.map((r) => (
        <div key={r.id} className="border-b border-border py-2 text-sm">
          <div className="flex items-center gap-2 text-xs text-muted">
            <span className="pill">{r.role}</span>
            <span>{r.created_at}</span>
            <span>{r.conversation_id}</span>
          </div>
          <div className="text-ink mt-1">{r.content}</div>
        </div>
      ))}
    </div>
  );
}

import { useEffect, useState } from 'react';
import { api } from '../lib/api';

const HEMI_COLORS: Record<string, string> = {
  executive: 'bg-primary',
  prefrontal: 'bg-accent',
  left: 'bg-success',
  right: 'bg-warning',
  cerebellum: 'bg-muted',
  limbic: 'bg-danger',
};

export default function AgentCenter() {
  const [agents, setAgents] = useState<any[]>([]);
  useEffect(() => { api('/api/agents').then(setAgents).catch(() => {}); }, []);

  return (
    <div>
      <h2 className="text-xl font-semibold mb-3">Agent Center</h2>
      <p className="text-muted text-sm mb-4">15 core agents online. 135 stubs unlock on demand.</p>
      <div className="grid grid-cols-2 gap-3">
        {agents.map((a) => (
          <div key={a.id} className="card p-4">
            <div className="flex items-center gap-2">
              <span className={`w-2 h-2 rounded-full ${HEMI_COLORS[a.hemisphere] || 'bg-muted'}`} />
              <div className="font-medium">{a.name}</div>
              <span className="pill ml-auto">{a.hemisphere}</span>
            </div>
            <div className="text-xs text-muted mt-2">{a.job}</div>
            {a.elo_scores && Object.keys(a.elo_scores).length > 0 && (
              <div className="text-[11px] text-muted mt-2">
                ELO: {Object.entries(a.elo_scores).map(([k, v]: any) =>
                  `${k} ${Math.round(v)}`).join(' · ')}
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}

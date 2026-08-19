import { useEffect, useState } from 'react';
import { api } from '../lib/api';
import { useAppStore } from '../stores/useAppStore';

export default function Dashboard() {
  const cost = useAppStore((s) => s.cost);
  const health = useAppStore((s) => s.health);
  const [agents, setAgents] = useState<any[]>([]);

  useEffect(() => {
    api('/api/agents').then(setAgents).catch(() => {});
  }, []);

  return (
    <div className="grid grid-cols-3 gap-4">
      <Card title="Today's spend" big={`$${cost.todayTotal.toFixed(4)}`} sub="vs daily budget" />
      <Card title="Session" big={`$${cost.sessionTotal.toFixed(4)}`} sub="since boot" />
      <Card title="Status" big={health.modelStatus} sub={`CPU ${Math.round(health.cpu)}% · RAM ${Math.round(health.ram)}%`} />
      <div className="card p-5 col-span-3">
        <h3 className="font-semibold mb-3">Agents online</h3>
        <div className="grid grid-cols-3 gap-3">
          {agents.map((a) => (
            <div key={a.id} className="border border-border rounded-lg p-3 bg-bg">
              <div className="flex items-center justify-between">
                <div className="font-medium text-ink">{a.name}</div>
                <span className="pill">{a.hemisphere}</span>
              </div>
              <div className="text-xs text-muted mt-1">{a.job}</div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

function Card({ title, big, sub }: { title: string; big: string; sub: string }) {
  return (
    <div className="card p-5">
      <div className="text-xs text-muted">{title}</div>
      <div className="text-2xl font-semibold text-ink mt-1">{big}</div>
      <div className="text-xs text-muted mt-1">{sub}</div>
    </div>
  );
}

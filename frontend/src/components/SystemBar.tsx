import { useEffect } from 'react';
import { useAppStore } from '../stores/useAppStore';
import { api } from '../lib/api';
import { Shield, Activity, Cpu } from 'lucide-react';

export function SystemBar() {
  const conscience = useAppStore((s) => s.conscienceStatus);
  const setHealth = useAppStore((s) => s.setHealth);
  const health = useAppStore((s) => s.health);

  useEffect(() => {
    const fetchHealth = async () => {
      try {
        const s = await api('/api/system/scan');
        setHealth({
          cpu: s.cpu.util_pct,
          ram: s.ram.pct,
          gpu: s.gpu.detected ? (s.gpu.devices?.[0]?.util_pct ?? null) : null,
          modelStatus: s.ollama_alive ? 'ollama' : (s.vllm_alive ? 'vllm' : 'none'),
        });
      } catch {}
    };
    fetchHealth();
    const t = setInterval(fetchHealth, 5000);
    return () => clearInterval(t);
  }, []);

  const conscienceColor = {
    aligned: 'text-success',
    reviewing: 'text-warning',
    flagged: 'text-danger',
  }[conscience];

  return (
    <div className="bg-surface border-t border-border px-5 flex items-center justify-between text-[11px] text-muted">
      <div className="flex items-center gap-4">
        <div className="flex items-center gap-1">
          <Shield size={12} className={conscienceColor} />
          Constitution: <span className="text-ink">{conscience}</span>
        </div>
        <div className="flex items-center gap-1">
          <Activity size={12} />
          Model: <span className="text-ink">{health.modelStatus}</span>
        </div>
      </div>
      <div className="flex items-center gap-4">
        <div className="flex items-center gap-1">
          <Cpu size={12} />
          CPU {Math.round(health.cpu)}%
        </div>
        <div>RAM {Math.round(health.ram)}%</div>
        {health.gpu !== null && <div>GPU {Math.round(health.gpu)}%</div>}
      </div>
    </div>
  );
}

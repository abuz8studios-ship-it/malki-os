import { useAppStore } from '../stores/useAppStore';
import { Sparkles, Wifi, WifiOff } from 'lucide-react';

export function TopBar() {
  const session = useAppStore((s) => s.session);
  const cost = useAppStore((s) => s.cost);
  const wsConnected = useAppStore((s) => s.wsConnected);

  return (
    <div className="bg-surface border-b border-border px-5 flex items-center justify-between">
      <div className="flex items-center gap-3">
        <Sparkles size={16} className="text-primary" />
        <div className="text-sm">
          <span className="text-muted">Persona:</span>{' '}
          <span className="font-medium">{session?.active_persona || 'Qadir Q3'}</span>
        </div>
      </div>
      <div className="flex items-center gap-4 text-xs">
        <div className="text-muted">
          Today: <span className="text-ink font-medium">${cost.todayTotal.toFixed(4)}</span>
        </div>
        <div className="text-muted">
          Session: <span className="text-ink font-medium">${cost.sessionTotal.toFixed(4)}</span>
        </div>
        {wsConnected
          ? <Wifi size={14} className="text-success" />
          : <WifiOff size={14} className="text-warning" />}
      </div>
    </div>
  );
}

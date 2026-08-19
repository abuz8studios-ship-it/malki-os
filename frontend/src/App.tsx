import { useEffect, useState } from 'react';
import { Routes, Route, Navigate, useNavigate } from 'react-router-dom';
import { Sidebar } from './components/Sidebar';
import { TopBar } from './components/TopBar';
import { SystemBar } from './components/SystemBar';
import Onboarding from './pages/Onboarding';
import Chat from './pages/Chat';
import Dashboard from './pages/Dashboard';
import CostEngine from './pages/CostEngine';
import Memory from './pages/Memory';
import Messages from './pages/Messages';
import AgentCenter from './pages/AgentCenter';
import Settings from './pages/Settings';
import Connections from './pages/Connections';
import { api } from './lib/api';
import { useAppStore } from './stores/useAppStore';
import { useEventBus } from './hooks/useEventBus';

export default function App() {
  const [booted, setBooted] = useState(false);
  const [needsOnboarding, setNeedsOnboarding] = useState(false);
  const setSession = useAppStore((s) => s.setSession);
  const navigate = useNavigate();

  useEventBus();

  useEffect(() => {
    let done = false;
    (async () => {
      // Health probe loop
      for (let i = 0; i < 60; i++) {
        try {
          const h = await api('/health');
          if (h.status === 'ok') break;
        } catch {}
        await new Promise(r => setTimeout(r, 500));
      }
      try {
        const sess = await api('/api/session');
        if (sess && sess.id) {
          setSession(sess);
        } else {
          setNeedsOnboarding(true);
        }
      } catch {
        setNeedsOnboarding(true);
      }
      if (!done) setBooted(true);
    })();
    return () => { done = true; };
  }, []);

  useEffect(() => {
    const w: any = (window as any).malki;
    if (w?.onNavigate) w.onNavigate((route: string) => navigate(route));
  }, []);

  if (!booted) {
    return (
      <div className="h-full w-full flex items-center justify-center bg-bg">
        <div className="text-muted text-sm">Booting Malki OS…</div>
      </div>
    );
  }

  if (needsOnboarding) {
    return <Onboarding onComplete={() => setNeedsOnboarding(false)} />;
  }

  return (
    <div className="h-full w-full grid grid-cols-[260px_1fr] bg-bg">
      <Sidebar />
      <div className="grid grid-rows-[56px_1fr_36px] min-h-0">
        <TopBar />
        <main className="overflow-auto p-6">
          <Routes>
            <Route path="/" element={<Navigate to="/chat" replace />} />
            <Route path="/chat" element={<Chat />} />
            <Route path="/dashboard" element={<Dashboard />} />
            <Route path="/cost" element={<CostEngine />} />
            <Route path="/memory" element={<Memory />} />
            <Route path="/messages" element={<Messages />} />
            <Route path="/agents" element={<AgentCenter />} />
            <Route path="/settings" element={<Settings />} />
            <Route path="/connections" element={<Connections />} />
            <Route path="*" element={<Navigate to="/chat" replace />} />
          </Routes>
        </main>
        <SystemBar />
      </div>
    </div>
  );
}

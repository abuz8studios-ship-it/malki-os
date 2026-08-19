import { useEffect } from 'react';
import { bus } from '../lib/ws';
import { useAppStore } from '../stores/useAppStore';

export function useEventBus() {
  const setCost = useAppStore((s) => s.setCost);
  const setTask = useAppStore((s) => s.setTask);
  const setConscience = useAppStore((s) => s.setConscience);
  const setWsConnected = useAppStore((s) => s.setWsConnected);

  useEffect(() => {
    bus.connect();
    setWsConnected(true);
    const off = bus.on((e) => {
      switch (e.type) {
        case 'cost.update':
          setCost({
            sessionTotal: e.payload.session_total ?? 0,
            todayTotal: e.payload.today_total ?? 0,
          });
          break;
        case 'task.created':
        case 'task.progress':
        case 'task.completed':
        case 'task.failed':
          setTask(e.payload.task_id, e.payload);
          break;
        case 'conscience.flag':
          setConscience('flagged');
          break;
        case 'system.health':
          setWsConnected(true);
          break;
      }
    });
    return () => { off(); };
  }, []);
}

// WebSocket event bus with auto-reconnect (exponential backoff).
import { apiUrl } from './api';

export type Event = { type: string; payload: any; ts?: number; source?: string };
type Handler = (e: Event) => void;

class EventBus {
  ws: WebSocket | null = null;
  handlers = new Set<Handler>();
  retry = 1000;

  async connect() {
    const base = (await apiUrl()).replace(/^http/, 'ws');
    this.ws = new WebSocket(base + '/ws/events');
    this.ws.onmessage = (e) => {
      try { const data = JSON.parse(e.data); this.handlers.forEach(h => h(data)); }
      catch {}
    };
    this.ws.onclose = () => {
      setTimeout(() => this.connect(), this.retry);
      this.retry = Math.min(this.retry * 2, 30000);
    };
    this.ws.onopen = () => { this.retry = 1000; };
  }

  on(h: Handler) { this.handlers.add(h); return () => this.handlers.delete(h); }
}

export const bus = new EventBus();

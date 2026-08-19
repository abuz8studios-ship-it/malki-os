// REST + SSE + WS clients for the FastAPI backend.

const FALLBACK_BASE = 'http://127.0.0.1:8900';

export async function apiUrl(): Promise<string> {
  // In Electron, window.malki.getBackendUrl returns the right port.
  // In a browser dev tab, fallback to the default. Wrap in timeout.
  const w: any = (typeof window !== 'undefined' ? (window as any).malki : null);
  if (!w?.getBackendUrl) return FALLBACK_BASE;
  try {
    const promise = Promise.resolve(w.getBackendUrl());
    const timeout = new Promise<string>((_, rej) => setTimeout(() => rej('timeout'), 1000));
    return (await Promise.race([promise, timeout])) || FALLBACK_BASE;
  } catch {
    return FALLBACK_BASE;
  }
}

export async function api<T = any>(path: string, init: RequestInit = {}): Promise<T> {
  const url = (await apiUrl()) + path;
  const ctl = new AbortController();
  const t = setTimeout(() => ctl.abort('timeout'), 30000);
  try {
    const res = await fetch(url, {
      headers: { 'Content-Type': 'application/json', ...(init.headers || {}) },
      signal: ctl.signal,
      ...init,
    });
    clearTimeout(t);
    if (!res.ok) {
      const text = await res.text().catch(() => '');
      throw new Error(`${res.status} ${res.statusText}${text ? ': ' + text.slice(0, 200) : ''}`);
    }
    return res.json();
  } catch (e: any) {
    clearTimeout(t);
    if (e?.name === 'AbortError') throw new Error('Request timed out — backend not responding on ' + url);
    throw e;
  }
}

export type ChatResponse = {
  response: string; cost_usd: number; model_used: string; agent_id: string;
  conversation_id: string; blocked: boolean; gated: boolean;
  reason?: string; task_id?: string;
  trace: Array<{ step: string; ts_ms: number; [k: string]: any }>;
};

export async function sendChat(message: string, conversation_id?: string): Promise<ChatResponse> {
  return api<ChatResponse>('/api/chat', { method: 'POST', body: JSON.stringify({ message, conversation_id }) });
}

export function streamChat(
  message: string, conversation_id: string | undefined,
  onToken: (chunk: string) => void, onDone: (convId: string) => void, onError: (e: any) => void
) {
  apiUrl().then((base) => {
    const url = `${base}/api/chat/stream?message=${encodeURIComponent(message)}` +
      (conversation_id ? `&conversation_id=${encodeURIComponent(conversation_id)}` : '');
    const es = new EventSource(url);
    es.onmessage = (e) => {
      try {
        const msg = JSON.parse(e.data);
        if (msg.type === 'token') onToken(msg.content);
        else if (msg.type === 'done') { onDone(msg.conversation_id); es.close(); }
      } catch (err) { onError(err); }
    };
    es.onerror = (e) => { onError(e); es.close(); };
  });
}

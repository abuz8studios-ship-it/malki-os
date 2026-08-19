import { useEffect, useRef, useState } from 'react';
import { sendChat } from '../lib/api';
import { useAppStore } from '../stores/useAppStore';
import { Send, Sparkles, Plug } from 'lucide-react';
import { Link } from 'react-router-dom';

export default function Chat() {
  const messages = useAppStore((s) => s.messages);
  const append = useAppStore((s) => s.appendMessage);

  const [input, setInput] = useState('');
  const [busy, setBusy] = useState(false);
  const [convId, setConvId] = useState<string | undefined>(undefined);
  const scrollerRef = useRef<HTMLDivElement>(null);

  useEffect(() => { scrollerRef.current?.scrollTo({ top: scrollerRef.current.scrollHeight }); }, [messages]);

  const onSend = async () => {
    if (!input.trim() || busy) return;
    const userMsg = input.trim();
    setInput(''); append({ role: 'user', content: userMsg });
    setBusy(true);
    try {
      const res = await sendChat(userMsg, convId);
      setConvId(res.conversation_id);
      const text = res.blocked ? `[blocked by constitution: ${res.reason}]` : res.response;
      append({ role: 'assistant', content: text, agent_id: res.agent_id, model_used: res.model_used, cost_usd: res.cost_usd, loop_trace: res.trace });
    } catch (e: any) {
      append({ role: 'assistant', content: `[error: ${e.message}]` });
    } finally { setBusy(false); }
  };

  const lastAssistant = [...messages].reverse().find(m => m.role === 'assistant');
  const noModel = lastAssistant?.content?.includes('All models failed') || lastAssistant?.model_used === 'none';

  return (
    <div className="h-full flex flex-col gap-4">
      <div ref={scrollerRef} className="flex-1 overflow-auto pr-2 flex flex-col gap-3">
        {messages.length === 0 && (
          <div className="card p-10 text-center" style={{ background: 'linear-gradient(135deg, #FFFCF5, var(--bg))' }}>
            <Sparkles size={28} style={{ color: 'var(--coral)' }} className="mx-auto mb-3" />
            <h2 className="text-2xl mb-2" style={{ fontFamily: 'Fraunces, serif' }}>Ready when you are.</h2>
            <p style={{ color: 'var(--muted)', fontSize: 14 }}>
              Every input goes through the 11-step agentic loop. Constitution gates active. Memory permanent.
            </p>
          </div>
        )}

        {messages.map((m, i) => (
          <div key={i} className={`max-w-[800px] ${m.role === 'user' ? 'self-end' : 'self-start'}`}>
            <div className="rounded-2xl p-4 text-sm whitespace-pre-wrap"
              style={m.role === 'user' ? {
                background: 'linear-gradient(135deg, var(--coral), var(--gold))', color: 'white',
                boxShadow: '0 6px 20px rgba(255,138,91,.25)'
              } : {
                background: '#FFFCF5', border: '1px solid var(--rule)', color: 'var(--ink)'
              }}>
              {m.content}
            </div>
            {m.role === 'assistant' && (m.agent_id || m.model_used) && (
              <div className="text-[11px] mt-1 px-2" style={{ color: 'var(--muted)' }}>
                {m.agent_id} · {m.model_used}
                {m.cost_usd !== undefined && ` · $${m.cost_usd.toFixed(5)}`}
              </div>
            )}
          </div>
        ))}

        {noModel && (
          <div className="card p-5" style={{ background: '#FFF7E8', borderColor: 'var(--gold)' }}>
            <div className="flex items-center gap-2 mb-2">
              <Plug size={16} style={{ color: 'var(--coral)' }} />
              <strong style={{ fontFamily: 'Fraunces, serif' }}>No AI engine connected yet</strong>
            </div>
            <p className="text-sm" style={{ color: 'var(--muted)' }}>
              The agentic loop is running, but it has nothing to call. Pick one of these:
            </p>
            <ul className="text-sm mt-2 space-y-1" style={{ color: 'var(--ink)' }}>
              <li>• <strong>Free + local:</strong> install Ollama from ollama.com (no keys, runs on your machine)</li>
              <li>• <strong>Cloud:</strong> paste an API key on the <Link to="/connections" style={{ color: 'var(--coral)', fontWeight: 600 }}>Connections page</Link></li>
            </ul>
            <Link to="/connections" className="btn-primary mt-3 inline-flex">Open Connections →</Link>
          </div>
        )}
      </div>

      <div className="card p-3 flex items-end gap-2" style={{ background: '#FFFCF5' }}>
        <textarea className="flex-1 resize-none p-2 outline-none bg-transparent" rows={2} placeholder="Ask. Build. Move."
          value={input} onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); onSend(); } }} />
        <button className="btn-primary" onClick={onSend} disabled={busy || !input.trim()}>
          <Send size={14} /> {busy ? 'Working…' : 'Send'}
        </button>
      </div>
    </div>
  );
}

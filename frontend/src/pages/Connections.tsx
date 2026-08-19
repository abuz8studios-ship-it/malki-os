import { useEffect, useState } from 'react';
import { api, apiUrl } from '../lib/api';

type Provider = {
  key: string; name: string; tagline: string; getKeyUrl: string;
  bg: string; oauth?: boolean;
};

const PROVIDERS: Provider[] = [
  { key: 'google',    name: 'Google',     tagline: 'Gmail · Calendar · Drive · Contacts',
    getKeyUrl: 'oauth', oauth: true,
    bg: 'linear-gradient(135deg, var(--coral), var(--gold))' },
  { key: 'ollama',    name: 'Ollama (local, FREE)', tagline: 'Run open models on this machine. No keys ever.',
    getKeyUrl: 'https://ollama.com/download',
    bg: 'linear-gradient(135deg, var(--leaf), var(--accent))' },
  { key: 'anthropic', name: 'Claude (Anthropic)',   tagline: 'Premium reasoning. $3/M in, $15/M out.',
    getKeyUrl: 'https://console.anthropic.com/settings/keys',
    bg: 'linear-gradient(135deg, var(--coral), var(--plum))' },
  { key: 'openai',    name: 'OpenAI (GPT-4o)',      tagline: 'GPT models. $2.5/M in, $10/M out.',
    getKeyUrl: 'https://platform.openai.com/api-keys',
    bg: 'linear-gradient(135deg, var(--leaf), var(--gold))' },
  { key: 'gemini',    name: 'Google Gemini',        tagline: 'Multimodal + 2M context. $0.10/M in.',
    getKeyUrl: 'https://aistudio.google.com/apikey',
    bg: 'linear-gradient(135deg, var(--accent), var(--plum))' },
  { key: 'deepseek',  name: 'DeepSeek',             tagline: 'Best value. $0.18/M flash, $0.55/M reasoner.',
    getKeyUrl: 'https://platform.deepseek.com/api_keys',
    bg: 'linear-gradient(135deg, var(--primary), var(--coral))' },
  { key: 'openrouter',name: 'OpenRouter',           tagline: 'One key, 200+ models. Universal fallback.',
    getKeyUrl: 'https://openrouter.ai/keys',
    bg: 'linear-gradient(135deg, var(--gold), var(--leaf))' },
  { key: 'perplexity',name: 'Perplexity',           tagline: 'Web-grounded answers. $5/M.',
    getKeyUrl: 'https://www.perplexity.ai/settings/api',
    bg: 'linear-gradient(135deg, var(--plum), var(--accent))' },
];

export default function Connections() {
  const [models, setModels] = useState<any>({ models: [] });
  const [keys, setKeys] = useState<Record<string, string>>({});
  const [pasting, setPasting] = useState<string | null>(null);
  const [pasteVal, setPasteVal] = useState('');
  const [saving, setSaving] = useState(false);
  const [msg, setMsg] = useState<string>('');

  useEffect(() => { api('/api/models').then(setModels).catch(() => {}); }, []);

  const enabledProviders = new Set<string>();
  (models.models || []).forEach((m: any) => { if (m.enabled) enabledProviders.add(m.provider); });

  const openExternal = (url: string) => {
    const w: any = (window as any).malki;
    if (w?.openExternal) w.openExternal(url);
    else window.open(url, '_blank');
  };

  const handleConnect = async (p: Provider) => {
    if (p.oauth && p.key === 'google') {
      const base = await apiUrl();
      window.open(base + '/api/oauth/google/start', '_blank', 'width=600,height=720');
      return;
    }
    openExternal(p.getKeyUrl);
    setPasting(p.key);
    setPasteVal('');
  };

  const savePaste = async () => {
    if (!pasting || !pasteVal.trim()) return;
    setSaving(true); setMsg('');
    try {
      // We piggyback the onboarding endpoint — it accepts api_keys partial updates.
      await api('/api/onboarding', {
        method: 'POST',
        body: JSON.stringify({
          user_name: 'Friend',
          api_keys: { [pasting]: pasteVal.trim() },
          privacy_mode: false,
        })
      });
      setMsg(`✓ ${pasting} key saved. Restart the chat to use it.`);
      setPasting(null); setPasteVal('');
      // refresh enabled state
      const fresh = await api('/api/models');
      setModels(fresh);
    } catch (e: any) {
      setMsg('Failed: ' + e.message);
    } finally { setSaving(false); }
  };

  return (
    <div className="space-y-6">
      <div>
        <div className="text-xs uppercase tracking-widest" style={{ color: 'var(--coral)', fontWeight: 700, letterSpacing: '0.16em' }}>Connections</div>
        <h2 className="text-3xl mt-2" style={{ fontFamily: 'Fraunces, serif' }}>Connect an AI engine.</h2>
        <p className="mt-2" style={{ color: 'var(--muted)', maxWidth: 640 }}>
          Pick any one to get going. Ollama is free and runs locally — that's the recommended start.
          Cloud providers are pay-as-you-go via API key. Google is OAuth (Gmail/Calendar integration).
        </p>
      </div>

      {msg && <div className="card p-3" style={{ background: '#F0FDF4', borderColor: 'var(--leaf)', color: '#166534' }}>{msg}</div>}

      <div className="grid grid-cols-2 gap-3">
        {PROVIDERS.map(p => {
          const isEnabled = enabledProviders.has(p.key);
          return (
            <div key={p.key} className="card overflow-hidden" style={{ border: isEnabled ? '2px solid var(--leaf)' : '1px solid var(--rule)' }}>
              <div className="h-2" style={{ background: p.bg }} />
              <div className="p-5">
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <h3 className="text-lg" style={{ fontFamily: 'Fraunces, serif' }}>{p.name}</h3>
                    <p className="text-sm mt-1" style={{ color: 'var(--muted)' }}>{p.tagline}</p>
                  </div>
                  {isEnabled && <span className="pill" style={{ background: '#DCFCE7', color: '#166534', borderColor: 'var(--leaf)' }}>connected</span>}
                </div>
                {pasting === p.key ? (
                  <div className="mt-4 flex flex-col gap-2">
                    <input type="password" autoFocus
                      placeholder={`Paste ${p.name} API key`}
                      className="border rounded-lg p-2 text-sm"
                      style={{ borderColor: 'var(--rule)', background: 'white' }}
                      value={pasteVal} onChange={(e) => setPasteVal(e.target.value)} />
                    <div className="flex gap-2">
                      <button className="btn-primary" onClick={savePaste} disabled={saving || !pasteVal.trim()}>
                        {saving ? 'Saving…' : 'Save'}
                      </button>
                      <button className="btn-ghost" onClick={() => setPasting(null)}>Cancel</button>
                    </div>
                  </div>
                ) : (
                  <button className="btn-primary mt-3 w-full justify-center" onClick={() => handleConnect(p)}>
                    {p.oauth ? 'Connect with OAuth →' : isEnabled ? 'Replace key' : 'Get key + connect →'}
                  </button>
                )}
              </div>
            </div>
          );
        })}
      </div>

      <div className="card p-5" style={{ background: '#FFF7E8' }}>
        <h3 className="text-lg mb-2" style={{ fontFamily: 'Fraunces, serif' }}>Honest note on "sign in with ChatGPT"</h3>
        <p className="text-sm" style={{ color: 'var(--muted)' }}>
          ChatGPT, Claude.ai, and Perplexity don't expose OAuth for third-party apps — there is no "sign in with my ChatGPT account"
          button anywhere on the internet because OpenAI / Anthropic / Perplexity don't offer one. The only way to use those
          models programmatically is via API keys from their developer consoles. We open the right page in your browser and
          give you a paste field. 30 seconds per provider, one time, done forever.
        </p>
        <p className="text-sm mt-3" style={{ color: 'var(--muted)' }}>
          Google + GitHub DO offer OAuth. Those buttons sign you in directly.
        </p>
      </div>
    </div>
  );
}

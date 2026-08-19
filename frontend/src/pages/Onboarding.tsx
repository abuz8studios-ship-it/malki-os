import { useState } from 'react';
import { api, apiUrl } from '../lib/api';

const SCREENS = ['welcome', 'name', 'mission', 'goals', 'permissions', 'connections', 'keys'];

export default function Onboarding({ onComplete }: { onComplete: () => void }) {
  const [step, setStep] = useState(0);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [data, setData] = useState({
    user_name: '', mission: '', goals: '',
    permissions: { desktop_control: false, file_read: true, file_write: false, shell_run: false },
    api_keys: { anthropic: '', deepseek: '', gemini: '', openai: '', openrouter: '' },
    privacy_mode: false,
  });

  const next = () => setStep((s) => Math.min(s + 1, SCREENS.length - 1));
  const back = () => setStep((s) => Math.max(s - 1, 0));

  const submit = async () => {
    setBusy(true); setErr(null);
    try {
      await api('/api/onboarding', { method: 'POST', body: JSON.stringify(data) });
      onComplete();
    } catch (e: any) {
      setErr(e?.message || 'Onboarding request failed. Backend may not be running.');
      setBusy(false);
    }
  };

  const skip = async () => {
    // Emergency exit — onboards as "Friend" with no goals/keys
    setBusy(true); setErr(null);
    try {
      await api('/api/onboarding', {
        method: 'POST',
        body: JSON.stringify({
          user_name: data.user_name || 'Friend',
          mission: '', goals: '',
          permissions: { file_read: true },
          api_keys: {},
          privacy_mode: true,
        }),
      });
      onComplete();
    } catch (e: any) {
      setErr(e?.message || 'Skip failed. Try Direct Mode below.');
      setBusy(false);
    }
  };

  // EMERGENCY: Direct mode bypass — works even if backend onboarding endpoint is broken
  const directMode = () => onComplete();

  const oauthGoogle = async () => {
    const base = await apiUrl();
    window.open(`${base}/api/oauth/google/start`, '_blank', 'width=500,height=650');
  };

  return (
    <div className="h-full w-full flex items-center justify-center bg-bg p-6">
      <div className="card w-full max-w-2xl p-10">
        <div className="text-right text-primary mb-2 text-lg" style={{ fontFamily: 'Fraunces, serif' }} dir="rtl">
          بسم الله الرحمن الرحيم
        </div>
        <div className="text-xs text-muted mb-6">Step {step + 1} of {SCREENS.length}</div>

        {step === 0 && (
          <div>
            <h1 className="text-3xl font-semibold mb-2" style={{ fontFamily: 'Fraunces, serif' }}>Welcome to Malki OS</h1>
            <p className="text-muted mb-6">Your sovereign mind. Your empire builder.<br />
              No data sent anywhere unless you choose. Local-first by default.</p>
            <button className="btn-primary" onClick={next}>Begin</button>
          </div>
        )}

        {step === 1 && (
          <div>
            <h2 className="text-2xl font-semibold mb-2" style={{ fontFamily: 'Fraunces, serif' }}>What's your name?</h2>
            <p className="text-muted mb-4">I'll use this to address you.</p>
            <input
              autoFocus
              className="w-full border border-border rounded-lg p-3 text-ink"
              placeholder="Your name"
              value={data.user_name}
              onChange={(e) => setData({ ...data, user_name: e.target.value })}
            />
            <div className="mt-6 flex gap-2">
              <button className="btn-ghost" onClick={back}>Back</button>
              <button className="btn-primary" disabled={!data.user_name.trim()} onClick={next}>Next</button>
            </div>
          </div>
        )}

        {step === 2 && (
          <div>
            <h2 className="text-2xl font-semibold mb-2" style={{ fontFamily: 'Fraunces, serif' }}>What are you building?</h2>
            <p className="text-muted mb-4">One sentence is enough. We can refine over time.</p>
            <textarea
              className="w-full border border-border rounded-lg p-3 text-ink min-h-[100px]"
              placeholder="e.g. A sovereign agentic OS that funds the rebuild of human infrastructure."
              value={data.mission}
              onChange={(e) => setData({ ...data, mission: e.target.value })}
            />
            <div className="mt-6 flex gap-2">
              <button className="btn-ghost" onClick={back}>Back</button>
              <button className="btn-primary" onClick={next}>Next</button>
            </div>
          </div>
        )}

        {step === 3 && (
          <div>
            <h2 className="text-2xl font-semibold mb-2" style={{ fontFamily: 'Fraunces, serif' }}>Top 3 goals — this quarter</h2>
            <p className="text-muted mb-4">Anything goes. I'll remember them.</p>
            <textarea
              className="w-full border border-border rounded-lg p-3 text-ink min-h-[140px]"
              placeholder="1) ...&#10;2) ...&#10;3) ..."
              value={data.goals}
              onChange={(e) => setData({ ...data, goals: e.target.value })}
            />
            <div className="mt-6 flex gap-2">
              <button className="btn-ghost" onClick={back}>Back</button>
              <button className="btn-primary" onClick={next}>Next</button>
            </div>
          </div>
        )}

        {step === 4 && (
          <div>
            <h2 className="text-2xl font-semibold mb-2" style={{ fontFamily: 'Fraunces, serif' }}>Permissions</h2>
            <p className="text-muted mb-4">You decide what I can touch. Changeable later.</p>
            {Object.entries(data.permissions).map(([k, v]) => (
              <label key={k} className="flex items-center gap-3 py-2">
                <input
                  type="checkbox"
                  checked={v}
                  onChange={(e) => setData({
                    ...data,
                    permissions: { ...data.permissions, [k]: e.target.checked }
                  })}
                />
                <span className="text-ink">{k.replace(/_/g, ' ')}</span>
              </label>
            ))}
            <label className="flex items-center gap-3 py-2 mt-4 border-t border-border pt-4">
              <input
                type="checkbox"
                checked={data.privacy_mode}
                onChange={(e) => setData({ ...data, privacy_mode: e.target.checked })}
              />
              <span className="text-ink">Privacy mode — never send data to any cloud model</span>
            </label>
            <div className="mt-6 flex gap-2">
              <button className="btn-ghost" onClick={back}>Back</button>
              <button className="btn-primary" onClick={next}>Next</button>
            </div>
          </div>
        )}

        {step === 5 && (
          <div>
            <h2 className="text-2xl font-semibold mb-2" style={{ fontFamily: 'Fraunces, serif' }}>Connect your accounts (optional)</h2>
            <p className="text-muted mb-4">Hook up Gmail, Calendar, Drive, GitHub. All OAuth — your password never touches Malki OS.</p>
            <div className="grid grid-cols-2 gap-3">
              <button onClick={oauthGoogle}
                className="border border-border rounded-lg p-4 text-left hover:border-primary transition">
                <div className="font-semibold">Google</div>
                <div className="text-xs text-muted mt-1">Gmail · Calendar · Drive · Contacts</div>
              </button>
              <button disabled className="border border-border rounded-lg p-4 text-left opacity-50">
                <div className="font-semibold">GitHub</div>
                <div className="text-xs text-muted mt-1">Coming soon</div>
              </button>
              <button disabled className="border border-border rounded-lg p-4 text-left opacity-50">
                <div className="font-semibold">Apple iCloud</div>
                <div className="text-xs text-muted mt-1">Coming soon</div>
              </button>
              <button disabled className="border border-border rounded-lg p-4 text-left opacity-50">
                <div className="font-semibold">Slack</div>
                <div className="text-xs text-muted mt-1">Coming soon</div>
              </button>
            </div>
            <p className="text-xs text-muted mt-3">You can connect later in Settings.</p>
            <div className="mt-6 flex gap-2">
              <button className="btn-ghost" onClick={back}>Back</button>
              <button className="btn-primary" onClick={next}>Next</button>
            </div>
          </div>
        )}

        {step === 6 && (
          <div>
            <h2 className="text-2xl font-semibold mb-2" style={{ fontFamily: 'Fraunces, serif' }}>API keys (optional)</h2>
            <p className="text-muted mb-4">Bring your own keys for cloud models. Skip if you want local-only.</p>
            {Object.entries(data.api_keys).map(([k, v]) => (
              <div key={k} className="mb-3">
                <label className="text-xs text-muted block mb-1">{k}</label>
                <input
                  type="password"
                  className="w-full border border-border rounded-lg p-2 text-ink text-sm"
                  placeholder="(leave blank to skip)"
                  value={v}
                  onChange={(e) => setData({
                    ...data,
                    api_keys: { ...data.api_keys, [k]: e.target.value }
                  })}
                />
              </div>
            ))}
            {err && (
              <div className="mt-4 p-3 rounded-lg border" style={{ background:'#FEF2F2', borderColor:'#FCA5A5', color:'#B91C1C' }}>
                <div className="font-semibold text-sm">Couldn't complete onboarding</div>
                <div className="text-sm mt-1">{err}</div>
                <div className="text-xs mt-2 opacity-80">Try "Skip & Begin" below, or "Direct Mode" to bypass entirely.</div>
              </div>
            )}
            <div className="mt-6 flex gap-2 flex-wrap">
              <button className="btn-ghost" onClick={back} disabled={busy}>Back</button>
              <button className="btn-primary" onClick={submit} disabled={busy}>
                {busy ? 'Working…' : 'Begin — Bismillah'}
              </button>
              <button className="btn-ghost" onClick={skip} disabled={busy}>
                Skip & Begin (local-only)
              </button>
              <button className="btn-ghost" onClick={directMode}
                style={{ marginLeft: 'auto', color: 'var(--muted)', fontSize: '12px' }}>
                Direct mode →
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

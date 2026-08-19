"""
OpenClaw provider loader — pulls the working AI engine registry from your existing
~/openclaw-backup-best-control/openclaw.json and ~/.codex/auth.json (ChatGPT OAuth).

After this runs, Malki OS knows about every provider you already authed:
ollama, openai-codex (your ChatGPT Plus account), opencode, opencode-go,
openrouter, google-generative-ai (Gemini), groq.
"""
from __future__ import annotations
import json
import os
import time
from pathlib import Path
from typing import Dict, List, Tuple

OPENCLAW_BACKUP = Path("C:/Users/wirec/openclaw-backup-best-control/openclaw.json")
OPENCLAW_LIVE   = Path("C:/Users/wirec/.openclaw/openclaw.json")
OPENCLAW_PROFILES = Path("C:/Users/wirec/.openclaw/agents/main/agent/auth-profiles.json")
CODEX_AUTH      = Path("C:/Users/wirec/.codex/auth.json")
CODEX_CONFIG    = Path("C:/Users/wirec/.codex/config.json")

# WSL/Linux fallback paths so the loader works either OS
WSL_HOME = os.environ.get("HOME", "")
if WSL_HOME:
    OPENCLAW_LIVE_LINUX = Path(WSL_HOME) / ".openclaw" / "openclaw.json"
else:
    OPENCLAW_LIVE_LINUX = None


def _read_json(path: Path) -> dict:
    try:
        if path and path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        pass
    return {}


def load_openclaw_providers() -> Dict[str, dict]:
    """
    Returns {provider_name: {api_key, base_url, models: [...]}}
    keyed by provider id (e.g. 'google-generative-ai', 'groq', 'openai-codex').
    """
    cfg = _read_json(OPENCLAW_BACKUP)
    if not cfg:
        cfg = _read_json(OPENCLAW_LIVE)
    if not cfg and OPENCLAW_LIVE_LINUX:
        cfg = _read_json(OPENCLAW_LIVE_LINUX)
    providers = ((cfg.get("models") or {}).get("providers") or {})
    out: Dict[str, dict] = {}
    for name, p in providers.items():
        if not isinstance(p, dict): continue
        out[name] = {
            "base_url": p.get("baseUrl", ""),
            "api_key":  p.get("apiKey", ""),
            "api_kind": p.get("api", ""),
            "models":   [m if isinstance(m, dict) else {"id": m} for m in (p.get("models") or [])],
        }
    return out


def load_chatgpt_oauth() -> dict:
    """
    Returns {connected, account_id, expires_at, mode} for the live ChatGPT subscription.
    Tokens themselves stay in the file — we just expose a status.
    """
    auth = _read_json(CODEX_AUTH)
    tokens = auth.get("tokens", {}) if isinstance(auth, dict) else {}
    return {
        "connected": bool(tokens.get("access_token") or tokens.get("refresh_token")),
        "mode": auth.get("auth_mode", ""),
        "account_id": tokens.get("account_id", ""),
        "last_refresh": auth.get("last_refresh", ""),
        "source": str(CODEX_AUTH),
    }


def load_authed_profiles() -> List[str]:
    """The list of OpenClaw auth profiles that are actually configured."""
    p = _read_json(OPENCLAW_PROFILES)
    return list((p.get("profiles") or {}).keys()) if isinstance(p, dict) else []


def to_malki_keys() -> Dict[str, str]:
    """
    Map OpenClaw provider names -> Malki's expected keys for backend.config.CONFIG.
    """
    providers = load_openclaw_providers()
    keys: Dict[str, str] = {}
    name_map = {
        "google-generative-ai": "gemini",
        "groq":                 "groq",
        "openrouter":           "openrouter",
        "deepseek":             "deepseek",
        "anthropic":            "anthropic",
        "openai":               "openai",
        "ollama":               "ollama",
    }
    for src, dst in name_map.items():
        api_key = providers.get(src, {}).get("api_key", "")
        if api_key and dst not in keys:
            keys[dst] = api_key
    return keys


def comprehensive_status() -> dict:
    return {
        "openclaw_providers": {k: {"has_key": bool(v.get("api_key")),
                                   "model_count": len(v.get("models") or []),
                                   "base_url": v.get("base_url", "")}
                                for k, v in load_openclaw_providers().items()},
        "chatgpt_oauth": load_chatgpt_oauth(),
        "authed_profiles": load_authed_profiles(),
    }

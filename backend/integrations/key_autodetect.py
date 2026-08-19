"""
Key auto-detector — scans the user's existing AI configs at startup.
Pulls keys from ~/.hermes/.env, ~/.openclaw/auth.json, %APPDATA%/Claude/claude_desktop_config.json
so Malki OS shows providers as ALREADY connected without re-entering anything.
"""
from __future__ import annotations
import json
import os
import re
from pathlib import Path
from typing import Dict, Tuple


HERMES_ENV = Path.home() / ".hermes" / ".env"
HERMES_AUTH = Path.home() / ".hermes" / "auth.json"
OPENCLAW_AUTH = Path.home() / ".openclaw" / "auth.json"
CLAUDE_DESKTOP_CFG = Path(os.environ.get("APPDATA", "")) / "Claude" / "claude_desktop_config.json"


# Map of env-var name → Malki provider key
ENV_KEY_MAP: Dict[str, str] = {
    "ANTHROPIC_API_KEY": "anthropic",
    "OPENAI_API_KEY":    "openai",
    "GOOGLE_API_KEY":    "gemini",
    "GEMINI_API_KEY":    "gemini",
    "DEEPSEEK_API_KEY":  "deepseek",
    "OPENROUTER_API_KEY":"openrouter",
    "PERPLEXITY_API_KEY":"perplexity",
    "GROQ_API_KEY":      "groq",
    "MISTRAL_API_KEY":   "mistral",
    "GITHUB_PERSONAL_ACCESS_TOKEN": "github",
    "GITHUB_TOKEN":      "github",
    "STRIPE_API_KEY":    "stripe",
    "CLOUDFLARE_API_TOKEN": "cloudflare",
}


def _parse_env_file(path: Path) -> Dict[str, str]:
    if not path.exists(): return {}
    out: Dict[str, str] = {}
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
        for line in text.splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line: continue
            k, v = line.split("=", 1)
            v = v.strip().strip('"').strip("'")
            if v: out[k.strip()] = v
    except Exception: pass
    return out


def _add_openclaw(keys: Dict[str, str], oauth: Dict[str, dict]) -> None:
    try:
        from .openclaw_loader import to_malki_keys, load_chatgpt_oauth, load_authed_profiles
        for prov, k in to_malki_keys().items():
            if prov not in keys: keys[prov] = k
        chat = load_chatgpt_oauth()
        if chat.get("connected"):
            oauth["chatgpt"] = chat
        oauth["openclaw_profiles"] = {"connected": True, "profiles": load_authed_profiles()}
    except Exception:
        pass


def detect_all() -> Tuple[Dict[str, str], Dict[str, dict]]:
    """
    Returns (api_keys_by_provider, oauth_status_by_service).

    api_keys_by_provider: {"anthropic": "sk-ant-...", "openai": "sk-...", ...}
    oauth_status_by_service: {"google": {"connected": True, ...}, ...}
    """
    keys: Dict[str, str] = {}
    oauth: Dict[str, dict] = {}

    # 1. ~/.hermes/.env
    hermes_env = _parse_env_file(HERMES_ENV)
    for ek, prov in ENV_KEY_MAP.items():
        if ek in hermes_env and hermes_env[ek] and prov not in keys:
            keys[prov] = hermes_env[ek]

    # 2. Process env vars (live shell)
    for ek, prov in ENV_KEY_MAP.items():
        v = os.environ.get(ek, "").strip()
        if v and prov not in keys:
            keys[prov] = v

    # 3. ~/.hermes/auth.json (Hermes' OAuth tokens)
    try:
        if HERMES_AUTH.exists():
            data = json.loads(HERMES_AUTH.read_text(encoding="utf-8"))
            for k, v in (data or {}).items():
                if isinstance(v, dict):
                    oauth[k] = {"connected": bool(v.get("access_token") or v.get("token") or v),
                                "source": "hermes_auth"}
    except Exception: pass

    # 4. %APPDATA%/Claude/claude_desktop_config.json (MCP servers Claude Desktop sees)
    try:
        if CLAUDE_DESKTOP_CFG.exists():
            data = json.loads(CLAUDE_DESKTOP_CFG.read_text(encoding="utf-8"))
            servers = data.get("mcpServers", {})
            oauth["claude_desktop"] = {
                "connected": True,
                "mcp_servers_installed": list(servers.keys()),
                "config_path": str(CLAUDE_DESKTOP_CFG),
            }
    except Exception: pass

    _add_openclaw(keys, oauth)
    return keys, oauth


def write_into_config():
    """Push the detected keys into Malki's CONFIG so the model router uses them immediately."""
    from ..config import CONFIG, update as update_config
    keys, oauth = detect_all()
    patch_models = {}
    for prov, key in keys.items():
        if prov in CONFIG.get("models", {}):
            patch_models[prov] = {**CONFIG["models"][prov], "key": key, "enabled": True}
    if patch_models:
        update_config({"models": {**CONFIG["models"], **patch_models}})
    return {"providers_detected": list(keys.keys()), "oauth_services": list(oauth.keys())}

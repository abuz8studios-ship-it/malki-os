"""
Malki OS — Configuration
Loads from .env + config.json. Read-only after boot.
"""
import os
import json
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.getenv("DATA_DIR", ROOT / "data"))
DATA_DIR.mkdir(parents=True, exist_ok=True)

CONFIG_FILE = DATA_DIR / "config.json"

DEFAULTS = {
    "version": "1.0.0",
    "backend_port": int(os.getenv("BACKEND_PORT", "8900")),
    "license_key": os.getenv("MALKI_LICENSE_KEY", "MALKI-FREE-0000000000000000"),
    "tier": "free",  # free | founder | managed | enterprise
    "privacy_mode": os.getenv("PRIVACY_MODE", "false").lower() == "true",
    "daily_budget_usd": float(os.getenv("DAILY_BUDGET_USD", "5.00")),
    "soft_limit_pct": float(os.getenv("SOFT_LIMIT_PCT", "0.80")),
    "hard_limit_pct": float(os.getenv("HARD_LIMIT_PCT", "1.00")),
    "active_persona": "qadir_q3",
    "models": {
        "ollama": {
            "host": os.getenv("OLLAMA_HOST", "http://localhost:11434"),
            "default": os.getenv("OLLAMA_DEFAULT_MODEL", "qwen2.5:7b"),
            "enabled": True
        },
        "vllm": {
            "host": os.getenv("VLLM_HOST", "http://localhost:8001"),
            "enabled": os.getenv("USE_VLLM", "false").lower() == "true"
        },
        "anthropic": {"key": os.getenv("ANTHROPIC_API_KEY", ""), "enabled": False},
        "deepseek":  {"key": os.getenv("DEEPSEEK_API_KEY", ""),  "enabled": False},
        "gemini":    {"key": os.getenv("GEMINI_API_KEY", ""),    "enabled": False},
        "openai":    {"key": os.getenv("OPENAI_API_KEY", ""),    "enabled": False},
        "openrouter":{"key": os.getenv("OPENROUTER_API_KEY", ""),"enabled": False},
        "managed": {
            "base": os.getenv("ABUZ8_API_BASE", "https://api.abuz8ai.com/v1"),
            "token": os.getenv("ABUZ8_LICENSE_TOKEN", ""),
            "enabled": False
        }
    },
    # Soft palette — vision sensitivity. Hardcoded.
    "theme": {
        "bg": "#F8FAFC", "surface": "#FFFFFF",
        "primary": "#2E75B6", "accent": "#5B9BD5",
        "text": "#2C3E50", "muted": "#94A3B8",
        "border": "#E2E8F0",
        "success": "#22C55E", "warning": "#F59E0B", "danger": "#EF4444",
    }
}


def _autodetect_provider_enables(cfg):
    for prov in ("anthropic", "deepseek", "gemini", "openai", "openrouter"):
        if cfg["models"][prov].get("key"):
            cfg["models"][prov]["enabled"] = True
    if cfg["models"]["managed"].get("token"):
        cfg["models"]["managed"]["enabled"] = True
    return cfg


def load() -> dict:
    if CONFIG_FILE.exists():
        try:
            on_disk = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        except Exception:
            on_disk = {}
    else:
        on_disk = {}
    merged = {**DEFAULTS, **on_disk}
    # nested merge for models
    merged["models"] = {**DEFAULTS["models"], **on_disk.get("models", {})}
    return _autodetect_provider_enables(merged)


def save(cfg: dict) -> None:
    CONFIG_FILE.write_text(json.dumps(cfg, indent=2), encoding="utf-8")


# Singleton config used app-wide. Mutate via update().
CONFIG = load()


def update(patch: dict) -> dict:
    global CONFIG
    CONFIG.update(patch)
    save(CONFIG)
    return CONFIG

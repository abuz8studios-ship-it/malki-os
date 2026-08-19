"""
Bridge client — import this from main.py.

  from bridge.bridge_client import ask_claude, BridgeDown

  answer = ask_claude("Draft the pitch in 3 sentences.", model="sonnet")

If the bridge is down or times out, raises BridgeDown so the caller can
fall back to local Q³ / Ollama.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

import httpx

BRIDGE_DIR = Path(r"E:\ABU\QADIR_CORE\bridge")
KEY_FILE   = BRIDGE_DIR / "bridge.key"
BASE_URL   = "http://127.0.0.1:7734"

class BridgeDown(Exception):
    """Bridge not reachable, crashed, or timed out."""

def _token() -> str:
    if not KEY_FILE.exists():
        raise BridgeDown(f"bridge token not found at {KEY_FILE}")
    return KEY_FILE.read_text().strip()

def bridge_health(timeout: float = 2.0) -> dict:
    try:
        with httpx.Client(timeout=timeout) as cl:
            r = cl.get(f"{BASE_URL}/health")
            r.raise_for_status()
            return r.json()
    except Exception as e:
        raise BridgeDown(f"health check failed: {e}") from e

def ask_claude(prompt: str,
               model: str = "sonnet",
               timeout: int = 120,
               meta: Optional[dict] = None) -> str:
    """
    Blocking call. Returns Claude Desktop's response as a string.
    Raises BridgeDown on unreachable/crashed/timed-out bridge.
    """
    # Fast failure if bridge is not up — saves the caller 120s.
    bridge_health()
    try:
        with httpx.Client(timeout=timeout + 10) as cl:
            r = cl.post(
                f"{BASE_URL}/think",
                headers={"X-Bridge-Token": _token(),
                         "Content-Type": "application/json"},
                content=json.dumps({
                    "prompt": prompt,
                    "model": model,
                    "timeout": timeout,
                    "meta": meta or {},
                }),
            )
    except httpx.TimeoutException as e:
        raise BridgeDown(f"http timeout after {timeout}s") from e
    except Exception as e:
        raise BridgeDown(f"http error: {e}") from e

    if r.status_code == 408:
        raise BridgeDown(f"claude desktop timeout (no outbox within {timeout}s)")
    if r.status_code >= 400:
        raise BridgeDown(f"bridge returned {r.status_code}: {r.text[:200]}")

    try:
        data = r.json()
    except Exception as e:
        raise BridgeDown(f"bad response json: {e}") from e

    if not data.get("success"):
        raise BridgeDown(f"bridge failure: {data.get('error','unknown')}")

    return data.get("content", "").strip()

def ask_or_fallback(prompt: str,
                    fallback,
                    model: str = "sonnet",
                    timeout: int = 120,
                    meta: Optional[dict] = None) -> str:
    """
    Try the bridge; on BridgeDown, call `fallback(prompt)` instead.
    `fallback` is any callable that takes the prompt string and returns a string.
    """
    try:
        return ask_claude(prompt, model=model, timeout=timeout, meta=meta)
    except BridgeDown:
        return fallback(prompt)

if __name__ == "__main__":
    # quick smoke test
    import sys
    q = " ".join(sys.argv[1:]) or "Reply with exactly: bridge online."
    try:
        print("Health:", bridge_health())
    except BridgeDown as e:
        print(f"[ERROR] bridge not up: {e}")
        sys.exit(2)
    try:
        print("Reply :", ask_claude(q, timeout=60))
    except BridgeDown as e:
        print(f"[TIMEOUT/ERROR] {e}")
        sys.exit(3)

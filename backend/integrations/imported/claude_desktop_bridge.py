"""
CLAUDE DESKTOP BRIDGE — v2 (ironclad)
=====================================
QadirCore backend <-> Claude Desktop, file-queue + HTTP, zero API cost.

Design:
  - Each request becomes a per-task file: bridge/inbox/<tid>.json
  - Claude Desktop (via Desktop Commander) watches bridge/inbox/, processes
    each task, writes bridge/outbox/<tid>.json, deletes the inbox file.
  - HTTP server on :7734 is the call-in surface for main.py.
  - Heartbeat file written every 10s; watchdog restarts us if it goes stale.
  - Shared secret from bridge/bridge.key gates HTTP writes (localhost-only
    defense-in-depth, not paranoia).

Endpoints:
  POST /think        -> enqueue, block until answer or timeout. Body:
                        {"prompt": "...", "model": "sonnet", "timeout": 120}
                        Header: X-Bridge-Token: <token from bridge.key>
  POST /enqueue      -> same but returns task_id immediately (non-blocking)
  GET  /poll/<tid>   -> poll for a result by task id (non-blocking)
  GET  /health       -> liveness check (no auth)
  GET  /stats        -> queue depth, recent throughput

Run: python E:/ABU/QADIR_CORE/bridge/claude_desktop_bridge.py
"""
from __future__ import annotations

import json
import os
import secrets
import signal
import sys
import threading
import time
from datetime import datetime
from http.server import HTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from typing import Optional

# ── paths / config ──────────────────────────────────────────
BRIDGE_DIR = Path(r"E:\ABU\QADIR_CORE\bridge")
INBOX_DIR  = BRIDGE_DIR / "inbox"
OUTBOX_DIR = BRIDGE_DIR / "outbox"
DONE_DIR   = BRIDGE_DIR / "done"
LOG_FILE   = BRIDGE_DIR / "bridge.log"
HEARTBEAT  = BRIDGE_DIR / "heartbeat.json"
KEY_FILE   = BRIDGE_DIR / "bridge.key"
STATS_FILE = BRIDGE_DIR / "stats.json"

PORT          = 7734
POLL          = 0.25        # queue poll interval (s)
HEARTBEAT_SEC = 10
DEFAULT_TIMEOUT = 120
MAX_PROMPT_BYTES = 256 * 1024   # 256 KB — room for big contexts

for d in (INBOX_DIR, OUTBOX_DIR, DONE_DIR):
    d.mkdir(parents=True, exist_ok=True)

# ── one-time token ──────────────────────────────────────────
if not KEY_FILE.exists():
    KEY_FILE.write_text(secrets.token_urlsafe(32))
    print(f"[bridge] new token written to {KEY_FILE}")
TOKEN = KEY_FILE.read_text().strip()

# ── stats ───────────────────────────────────────────────────
_stats_lock = threading.Lock()
_stats = {
    "started_at": datetime.now().isoformat(),
    "requests_total": 0,
    "requests_ok": 0,
    "requests_timeout": 0,
    "requests_error": 0,
    "avg_latency_ms": 0,
    "last_task_id": None,
}

def bump(key: str, val: int = 1) -> None:
    with _stats_lock:
        _stats[key] = _stats.get(key, 0) + val

def record_latency(ms: int) -> None:
    with _stats_lock:
        n = _stats["requests_ok"]
        prev = _stats["avg_latency_ms"]
        _stats["avg_latency_ms"] = int(((prev * (n - 1)) + ms) / max(n, 1))

def write_stats() -> None:
    with _stats_lock:
        STATS_FILE.write_text(json.dumps(_stats, indent=2))

# ── logging ─────────────────────────────────────────────────
_log_lock = threading.Lock()
def log(msg: str, level: str = "INFO") -> None:
    line = f"[{datetime.now().isoformat(timespec='seconds')}] {level:5s} {msg}"
    print(line, flush=True)
    try:
        with _log_lock, open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass  # never let logging kill the bridge

# ── queue helpers (per-task files) ──────────────────────────
def enqueue(tid: str, prompt: str, model: str, meta: dict | None = None) -> Path:
    task = {
        "task_id": tid,
        "prompt": prompt,
        "model": model,
        "created_at": datetime.now().isoformat(),
        "meta": meta or {},
    }
    p = INBOX_DIR / f"{tid}.json"
    tmp = p.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(task, indent=2))
    tmp.replace(p)  # atomic on NTFS
    return p

def poll_outbox(tid: str) -> Optional[dict]:
    p = OUTBOX_DIR / f"{tid}.json"
    if not p.exists():
        return None
    try:
        data = json.loads(p.read_text())
    except Exception as e:
        log(f"malformed outbox {tid}: {e}", "WARN")
        return None
    # archive to done/ so we can audit, but don't block next tasks
    try:
        (DONE_DIR / f"{tid}.json").write_text(p.read_text())
        p.unlink()
    except Exception as e:
        log(f"archive {tid} failed: {e}", "WARN")
    return data

def wait_for_outbox(tid: str, timeout: int) -> Optional[dict]:
    deadline = time.time() + timeout
    while time.time() < deadline:
        r = poll_outbox(tid)
        if r is not None:
            return r
        time.sleep(POLL)
    return None

def queue_depth() -> int:
    try:
        return len([p for p in INBOX_DIR.glob("*.json") if not p.name.endswith(".tmp")])
    except Exception:
        return -1

# ── HTTP handler ────────────────────────────────────────────
class BridgeHandler(BaseHTTPRequestHandler):

    # silence stdlib access log — we log our own
    def log_message(self, *a, **kw):
        return

    def _json(self, code: int, data: dict) -> None:
        body = json.dumps(data).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _require_token(self) -> bool:
        got = self.headers.get("X-Bridge-Token", "")
        if not secrets.compare_digest(got, TOKEN):
            self._json(401, {"error": "invalid bridge token"})
            return False
        return True

    def _read_json(self) -> Optional[dict]:
        n = int(self.headers.get("Content-Length", 0))
        if n <= 0 or n > MAX_PROMPT_BYTES:
            self._json(413, {"error": f"payload size {n} out of range"})
            return None
        try:
            return json.loads(self.rfile.read(n))
        except Exception as e:
            self._json(400, {"error": f"bad JSON: {e}"})
            return None

    # ── routes ──
    def do_GET(self):
        try:
            if self.path == "/health":
                return self._health()
            if self.path == "/stats":
                write_stats()
                return self._json(200, _stats)
            if self.path.startswith("/poll/"):
                tid = self.path.split("/poll/", 1)[1].strip()
                if not tid:
                    return self._json(400, {"error": "missing task_id"})
                r = poll_outbox(tid)
                if r is None:
                    return self._json(202, {"task_id": tid, "status": "pending",
                                             "queue_depth": queue_depth()})
                return self._json(200, {"task_id": tid, "status": "ready",
                                        "content": r.get("content", ""),
                                        "meta": r.get("meta", {})})
            return self._json(404, {"error": "unknown route"})
        except Exception as e:
            log(f"GET {self.path} crashed: {e}", "ERROR")
            try:
                self._json(500, {"error": "internal"})
            except Exception:
                pass

    def do_POST(self):
        try:
            if self.path == "/think":
                return self._think(block=True)
            if self.path == "/enqueue":
                return self._think(block=False)
            return self._json(404, {"error": "unknown route"})
        except Exception as e:
            log(f"POST {self.path} crashed: {e}", "ERROR")
            try:
                self._json(500, {"error": "internal"})
            except Exception:
                pass

    # ── handlers ──
    def _health(self):
        self._json(200, {
            "status": "online",
            "port": PORT,
            "queue_depth": queue_depth(),
            "heartbeat_age_sec": _heartbeat_age(),
            "uptime_sec": int(time.time() - _start_time),
        })

    def _think(self, block: bool):
        if not self._require_token():
            return
        data = self._read_json()
        if data is None:
            return
        prompt = (data.get("prompt") or "").strip()
        if not prompt:
            return self._json(400, {"error": "empty prompt"})
        model = data.get("model") or "sonnet"
        timeout = int(data.get("timeout") or DEFAULT_TIMEOUT)
        timeout = max(5, min(timeout, 600))
        meta = data.get("meta") or {}

        tid = f"t_{int(time.time() * 1000)}_{secrets.token_hex(3)}"
        enqueue(tid, prompt, model, meta)
        bump("requests_total")
        _stats["last_task_id"] = tid
        log(f"IN  {tid} model={model} chars={len(prompt)} block={block}")

        if not block:
            return self._json(202, {"task_id": tid, "status": "enqueued",
                                    "queue_depth": queue_depth()})

        t0 = time.time()
        r = wait_for_outbox(tid, timeout)
        if r is None:
            bump("requests_timeout")
            log(f"TIMEOUT {tid} after {timeout}s", "WARN")
            return self._json(408, {"success": False, "task_id": tid,
                                    "error": "timeout waiting for Claude Desktop"})
        elapsed = int((time.time() - t0) * 1000)
        bump("requests_ok")
        record_latency(elapsed)
        log(f"OUT {tid} chars={len(r.get('content',''))} latency={elapsed}ms")
        return self._json(200, {"success": True, "task_id": tid,
                                "content": r.get("content", ""),
                                "meta": r.get("meta", {}),
                                "latency_ms": elapsed})

# ── heartbeat + stats writer ────────────────────────────────
_start_time = time.time()
_hb_stop = threading.Event()

def _heartbeat_age() -> float:
    try:
        if HEARTBEAT.exists():
            return time.time() - HEARTBEAT.stat().st_mtime
    except Exception:
        pass
    return 1e9

def heartbeat_loop():
    while not _hb_stop.is_set():
        try:
            HEARTBEAT.write_text(json.dumps({
                "pid": os.getpid(),
                "ts": datetime.now().isoformat(),
                "uptime_sec": int(time.time() - _start_time),
                "queue_depth": queue_depth(),
            }))
            write_stats()
        except Exception as e:
            log(f"heartbeat failed: {e}", "WARN")
        _hb_stop.wait(HEARTBEAT_SEC)

# ── main ────────────────────────────────────────────────────
def main():
    log(f"Bridge starting :{PORT}")
    log(f"Inbox  dir : {INBOX_DIR}")
    log(f"Outbox dir : {OUTBOX_DIR}")
    log(f"Token      : {TOKEN[:8]}... (full token in {KEY_FILE})")

    hb = threading.Thread(target=heartbeat_loop, daemon=True, name="heartbeat")
    hb.start()

    # graceful shutdown
    def _shutdown(*_):
        log("SIGINT/TERM — shutting down")
        _hb_stop.set()
        try:
            server.shutdown()
        except Exception:
            pass
    signal.signal(signal.SIGINT, _shutdown)
    try:
        signal.signal(signal.SIGTERM, _shutdown)
    except Exception:
        pass  # Windows: SIGTERM may not be available

    server = HTTPServer(("127.0.0.1", PORT), BridgeHandler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        _shutdown()
    except Exception as e:
        log(f"FATAL: {e}", "ERROR")
        sys.exit(1)
    finally:
        log("Bridge stopped")

if __name__ == "__main__":
    main()

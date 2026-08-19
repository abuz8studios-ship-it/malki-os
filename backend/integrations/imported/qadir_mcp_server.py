"""
Qadir Core — MCP Server (stdio)
================================
Exposes Qadir's tool registry to Claude Desktop via the Model Context Protocol.

Claude Desktop (brain) ──MCP──► this server ──in-process──► tool_registry.execute()

Install in Claude Desktop:
  %APPDATA%\\Claude\\claude_desktop_config.json
  {
    "mcpServers": {
      "qadir": {
        "command": "python",
        "args": ["E:\\\\ABU\\\\QADIR_CORE\\\\bridge\\\\qadir_mcp_server.py"]
      }
    }
  }

Restart Claude Desktop. Qadir's tools appear in the tool picker.

Design notes:
  - Stdio transport (standard MCP over stdin/stdout JSON-RPC 2.0)
  - Full tool surface by default (env MCP_CURATED_ONLY=1 for reduced set)
  - Schema translation: tool_registry uses OpenAI-format, MCP uses the same JSON Schema
    so we just copy spec.function.{name,description,parameters} → inputSchema.
  - Dispatches synchronously into tool_registry.execute(); result serialized as text.
  - Writes every call to bridge/mcp_audit.jsonl so you can see what Claude pulled.
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path
from typing import Any

# Make the Qadir package importable regardless of CWD (Claude Desktop launches us blind)
QADIR_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(QADIR_ROOT))

from brains.tools import tool_registry  # noqa: E402
from bridge.context_manager import context_manager  # Add context manager import

# ─── Curated tool allow-list ─────────────────────────────────────────────────
# Keep Claude Desktop's tool picker clean. Override via MCP_EXPOSE_ALL=1.
CURATED_TOOLS = {
    # Filesystem
    "file_read", "file_write", "list_dir",
    # Shell (expanded allowlist in tool_registry)
    "shell_exec",
    # Memory (L1-R1)
    "memory_write", "memory_search", "memory_get_facts",
    # Revenue (real-money-only R1)
    "revenue_log",
    # Web
    "web_search",
    # System
    "system_status", "integrity_check",
    # URF math
    "urf_score",
    # Deep reasoning (routes to Chimera council)
    "deep_think",
    # Self-extension
    "propose_new_tool",
    # Browser (Playwright + persistent Chrome)
    "browser_navigate", "browser_click", "browser_fill", "browser_read",
    "browser_screenshot", "browser_evaluate", "browser_wait_for",
    "browser_new_tab", "browser_list_tabs", "browser_switch_tab",
    "browser_back", "browser_cookies", "browser_close", "browser_status",
    # Desktop control
    "screenshot", "click", "type_text", "key_press",
    "get_active_window", "launch_app", "read_screen_text",
    # Bridge
    "bridge_status",
    # Enhanced context management
    "context_manager",
    # CEO Commander additions — email, social, deploy, CRM, agents
    "gmail_send", "gmail_search", "gmail_drafts_list",
    "social_post",
    "telegram_send",
    "comfyui_generate", "comfyui_video", "comfyui_music",
    "comfyui_img2img", "comfyui_upscale",
    "git_status", "git_commit", "git_push", "git_pull", "git_diff", "git_log",
    "crm_contact_add", "crm_deal_add", "crm_deals_list", "crm_activity_log",
    "audit_verify",
    "call_subordinate", "spawn_subagent",
    "brain_dispatch", "brain_council",
    "docker_ps", "docker_run",
    "stripe_balance", "stripe_list_customers",
    "value_scan", "value_score_one",
    # Slash commands (meta-tool)
    "slash_command",
}

AUDIT_LOG = Path(__file__).parent / "mcp_audit.jsonl"
SERVER_LOG = Path(__file__).parent / "mcp_server.log"


def _log(msg: str) -> None:
    """Append to server log (stderr would pollute the JSON-RPC stream)."""
    try:
        with SERVER_LOG.open("a", encoding="utf-8") as f:
            f.write(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {msg}\n")
    except Exception:
        pass


def _audit(event: str, payload: dict) -> None:
    try:
        with AUDIT_LOG.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"ts": time.time(), "event": event, **payload}, default=str) + "\n")
    except Exception:
        pass


def _translate_tool(name: str, entry: dict) -> dict:
    """Translate a tool_registry entry to MCP tool descriptor."""
    fn_spec = entry.get("spec", {}).get("function", {})
    params = fn_spec.get("parameters") or {"type": "object", "properties": {}}
    return {
        "name": name,
        "description": fn_spec.get("description", f"Qadir tool: {name}"),
        "inputSchema": params,
    }


def _exposed_tools() -> list[dict]:
    curated_only = os.environ.get("MCP_CURATED_ONLY") == "1"
    if curated_only:
        allowed = CURATED_TOOLS & set(tool_registry.TOOLS.keys())
    else:
        allowed = set(tool_registry.TOOLS.keys())
    return [_translate_tool(n, tool_registry.TOOLS[n]) for n in sorted(allowed)]


# ─── JSON-RPC 2.0 over stdio ─────────────────────────────────────────────────

SERVER_INFO = {"name": "qadir-core", "version": "1.0.0"}
PROTOCOL_VERSION = "2024-11-05"


def _resp(req_id: Any, result: Any = None, error: dict | None = None) -> dict:
    msg: dict = {"jsonrpc": "2.0", "id": req_id}
    if error is not None:
        msg["error"] = error
    else:
        msg["result"] = result
    return msg


def _handle(request: dict) -> dict | None:
    method = request.get("method")
    req_id = request.get("id")
    params = request.get("params") or {}

    # ─ Lifecycle ─
    if method == "initialize":
        return _resp(req_id, {
            "protocolVersion": PROTOCOL_VERSION,
            "serverInfo": SERVER_INFO,
            "capabilities": {
                "tools": {"listChanged": False},
            },
        })
    if method == "notifications/initialized":
        _audit("initialized", {})
        return None  # notification, no response

    # ─ Tools ─
    if method == "tools/list":
        tools = _exposed_tools()
        _audit("tools/list", {"count": len(tools)})
        return _resp(req_id, {"tools": tools})

    if method == "tools/call":
        name = params.get("name", "")
        args = params.get("arguments") or {}
        _audit("tools/call", {"name": name, "args": args})
        try:
            # Handle context management for large context models
            if name == "context_manager":
                # Process context manager operations
                operation = args.get("operation")
                if operation == "set_size":
                    size = args.get("size", 100000)
                    success = context_manager.set_context_size(size)
                    result = {"success": success, "size": size}
                elif operation == "get_size":
                    result = {"size": context_manager.get_context_size()}
                elif operation == "add":
                    item = args.get("item")
                    context_manager.add_to_context(item)
                    result = {"success": True}
                elif operation == "get":
                    result = {"context": context_manager.get_context()}
                elif operation == "clear":
                    context_manager.clear_context()
                    result = {"success": True}
                elif operation == "trim":
                    target_tokens = args.get("target_tokens", 50000)
                    context_manager.trim_context(target_tokens)
                    result = {"success": True}
                elif operation == "save":
                    filename = args.get("filename", "context_save.txt")
                    success = context_manager.save_context(filename)
                    result = {"success": success}
                elif operation == "load":
                    filename = args.get("filename", "context_save.txt")
                    success = context_manager.load_context(filename)
                    result = {"success": success}
                else:
                    result = {"error": "Unknown context operation"}
            else:
                result = tool_registry.execute(name, args)
            # MCP response: content is a list of content blocks.
            text = json.dumps(result, default=str, indent=2) if not isinstance(result, str) else result
            is_error = isinstance(result, dict) and "error" in result
            return _resp(req_id, {
                "content": [{"type": "text", "text": text}],
                "isError": is_error,
            })
        except Exception as e:
            _audit("tools/call-error", {"name": name, "err": str(e)})
            return _resp(req_id, error={"code": -32000, "message": f"tool execution failed: {e}"})

    # ─ Ping ─
    if method == "ping":
        return _resp(req_id, {})

    # Unknown method
    if req_id is not None:
        return _resp(req_id, error={"code": -32601, "message": f"method not found: {method}"})
    return None


def _stdio_loop() -> None:
    """Synchronous line-based JSON-RPC loop over stdin/stdout.

    We deliberately DON'T use asyncio — Windows ProactorEventLoop chokes on
    stdin pipe handles (OSError WinError 6). Sync line reads are portable,
    single-threaded-safe, and perfectly adequate for MCP's JSON-RPC cadence.
    Each request is handled, response flushed, then block for next line.
    """
    # Force utf-8 on both streams — Claude Desktop speaks utf-8, Windows
    # defaults to cp1252 which mangles non-ASCII.
    try:
        sys.stdin.reconfigure(encoding="utf-8", errors="replace")
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

    _log(f"server boot · {len(_exposed_tools())} tools exposed · full_access={os.environ.get('MCP_CURATED_ONLY')!='1'}")

    while True:
        line = sys.stdin.readline()
        if not line:
            _log("stdin closed, shutting down")
            return
        line = line.strip()
        if not line:
            continue
        try:
            request = json.loads(line)
        except json.JSONDecodeError as e:
            _log(f"json decode failed: {e} · line={line!r}")
            continue

        try:
            response = _handle(request)
        except Exception as e:
            _log(f"handler crash: {e}")
            response = _resp(request.get("id"), error={"code": -32603, "message": str(e)})

        if response is not None:
            out = json.dumps(response, default=str) + "\n"
            sys.stdout.write(out)
            sys.stdout.flush()


def main() -> None:
    try:
        _stdio_loop()
    except KeyboardInterrupt:
        _log("keyboard interrupt, clean exit")
    except Exception as e:
        _log(f"FATAL: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()

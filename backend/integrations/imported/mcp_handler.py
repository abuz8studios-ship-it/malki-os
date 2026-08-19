"""
Q³ MCP handler — connects to external Model Context Protocol servers
and surfaces their tools inside Q³'s tool registry at runtime.

Inspired by AgentZero's helpers/mcp_handler.py.

Supported transports (in order of preference):
  1. stdio — spawn an MCP server as a subprocess, speak JSON-RPC over stdin/stdout.
     This is how Anthropic's reference servers (filesystem, github, google-drive, slack)
     usually ship — a `npx` or `uvx` command.
  2. HTTP/SSE — an MCP server listening on a URL.

Configuration at config/mcp_servers.json:
  {
    "servers": [
      {
        "name": "github",
        "transport": "stdio",
        "command": "npx",
        "args": ["-y", "@modelcontextprotocol/server-github"],
        "env": {"GITHUB_PERSONAL_ACCESS_TOKEN": "ghp_..."},
        "enabled": true
      },
      {
        "name": "google-drive",
        "transport": "stdio",
        "command": "npx",
        "args": ["-y", "@modelcontextprotocol/server-gdrive"],
        "enabled": false
      }
    ]
  }

On backend boot, `MCPRegistry.bootstrap()` spawns every enabled server, performs
JSON-RPC `initialize` + `tools/list`, and registers each discovered tool into the
Q³ tool registry with a synthetic function that relays calls back over JSON-RPC.
"""
from __future__ import annotations

import json
import os
import subprocess
import threading
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

CORE = Path(__file__).resolve().parent.parent
CONFIG_PATH = CORE / "config" / "mcp_servers.json"


@dataclass
class MCPServer:
    name: str
    transport: str = "stdio"
    command: str = ""
    args: list[str] = field(default_factory=list)
    env: dict[str, str] = field(default_factory=dict)
    enabled: bool = True
    url: str = ""
    # runtime
    process: subprocess.Popen | None = None
    tools: list[dict] = field(default_factory=list)
    error: str = ""
    req_id: int = 0
    lock: threading.Lock = field(default_factory=threading.Lock)
    reader_thread: threading.Thread | None = None
    pending: dict[int, dict] = field(default_factory=dict)


class MCPRegistry:
    """Singleton — spawn + track all configured MCP servers."""
    def __init__(self):
        self.servers: dict[str, MCPServer] = {}
        self.loaded = False

    def _default_config(self) -> dict:
        return {
            "servers": [
                {
                    "name": "filesystem",
                    "transport": "stdio",
                    "command": "npx",
                    "args": ["-y", "@modelcontextprotocol/server-filesystem", str(CORE)],
                    "enabled": False,
                    "note": "enable to let Q³ read/write files via the official MCP fs server",
                },
                {
                    "name": "github",
                    "transport": "stdio",
                    "command": "npx",
                    "args": ["-y", "@modelcontextprotocol/server-github"],
                    "env": {"GITHUB_PERSONAL_ACCESS_TOKEN": ""},
                    "enabled": False,
                    "note": "paste GITHUB_PERSONAL_ACCESS_TOKEN in env and flip enabled",
                },
                {
                    "name": "google-drive",
                    "transport": "stdio",
                    "command": "npx",
                    "args": ["-y", "@modelcontextprotocol/server-gdrive"],
                    "enabled": False,
                    "note": "uses google OAuth from credentials/google.json",
                },
            ]
        }

    def load_config(self) -> dict:
        if not CONFIG_PATH.exists():
            CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
            CONFIG_PATH.write_text(json.dumps(self._default_config(), indent=2))
            return self._default_config()
        try:
            return json.loads(CONFIG_PATH.read_text())
        except Exception:
            return self._default_config()

    def save_config(self, cfg: dict):
        CONFIG_PATH.write_text(json.dumps(cfg, indent=2))

    def _spawn_stdio(self, srv: MCPServer):
        env = {**os.environ, **srv.env}
        try:
            srv.process = subprocess.Popen(
                [srv.command, *srv.args],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                env=env, text=True, bufsize=1,
            )
        except FileNotFoundError as e:
            srv.error = f"command not found: {srv.command} ({e})"
            return
        except Exception as e:
            srv.error = str(e)
            return

        # Reader thread to parse JSON-RPC responses
        def _reader():
            while srv.process and srv.process.stdout:
                line = srv.process.stdout.readline()
                if not line:
                    break
                line = line.strip()
                if not line:
                    continue
                try:
                    msg = json.loads(line)
                    if "id" in msg and msg["id"] in srv.pending:
                        srv.pending[msg["id"]] = msg
                except Exception:
                    pass
        srv.reader_thread = threading.Thread(target=_reader, daemon=True)
        srv.reader_thread.start()

    def _rpc(self, srv: MCPServer, method: str, params: dict | None = None, timeout: float = 8.0) -> dict:
        if not srv.process or srv.process.poll() is not None:
            return {"error": "server not running"}
        with srv.lock:
            srv.req_id += 1
            rid = srv.req_id
            srv.pending[rid] = None
            req = {"jsonrpc": "2.0", "id": rid, "method": method, "params": params or {}}
            try:
                srv.process.stdin.write(json.dumps(req) + "\n")
                srv.process.stdin.flush()
            except Exception as e:
                return {"error": f"write failed: {e}"}
        deadline = time.time() + timeout
        while time.time() < deadline:
            if srv.pending.get(rid) is not None:
                r = srv.pending.pop(rid)
                return r.get("result") or {"error": r.get("error", "unknown")}
            time.sleep(0.02)
        return {"error": "rpc timeout"}

    def _initialize(self, srv: MCPServer):
        self._rpc(srv, "initialize", {
            "protocolVersion": "2024-11-05",
            "capabilities": {},
            "clientInfo": {"name": "qadir-core", "version": "0.3.0"},
        })
        self._rpc(srv, "notifications/initialized")  # no-op

    def _list_tools(self, srv: MCPServer) -> list[dict]:
        r = self._rpc(srv, "tools/list")
        if isinstance(r, dict) and "tools" in r:
            return r["tools"]
        return []

    def _respawn(self, srv: MCPServer) -> bool:
        """Re-spawn + re-initialize a server whose process died. Returns True on success."""
        # Drop stale refs
        srv.process = None
        srv.pending.clear()
        srv.error = ""
        if srv.transport != "stdio":
            srv.error = f"respawn only supported for stdio (not {srv.transport})"
            return False
        self._spawn_stdio(srv)
        if srv.error:
            return False
        try:
            self._initialize(srv)
            srv.tools = self._list_tools(srv)
        except Exception as e:
            srv.error = f"reinit failed: {e}"
            return False
        return True

    def call_tool(self, server_name: str, tool_name: str, args: dict) -> dict:
        srv = self.servers.get(server_name)
        if not srv:
            return {"error": f"mcp server not registered: {server_name}"}
        # Respawn if dead (many stdio MCP servers exit shortly after list_tools)
        if not srv.process or srv.process.poll() is not None:
            if not self._respawn(srv):
                return {"error": f"mcp server not running and respawn failed: {srv.error or 'unknown'}"}
        r = self._rpc(srv, "tools/call", {"name": tool_name, "arguments": args}, timeout=30)
        # If still wedged, try one more respawn + retry
        if isinstance(r, dict) and r.get("error") in ("server not running", "rpc timeout", "write failed"):
            if self._respawn(srv):
                r = self._rpc(srv, "tools/call", {"name": tool_name, "arguments": args}, timeout=30)
        return r

    def bootstrap(self) -> dict:
        """Spawn every enabled server + register their tools in the Q³ registry."""
        cfg = self.load_config()
        from brains.tools.tool_registry import TOOLS  # lazy — avoid circular
        spawned = []
        skipped = []
        for entry in cfg.get("servers", []):
            if not entry.get("enabled"):
                skipped.append(entry.get("name", "?"))
                continue
            srv = MCPServer(
                name=entry["name"],
                transport=entry.get("transport", "stdio"),
                command=entry.get("command", ""),
                args=entry.get("args", []),
                env=entry.get("env", {}) or {},
                enabled=True,
                url=entry.get("url", ""),
            )
            if srv.transport == "stdio":
                self._spawn_stdio(srv)
                if srv.error:
                    spawned.append({"name": srv.name, "ok": False, "error": srv.error})
                    continue
                try:
                    self._initialize(srv)
                    srv.tools = self._list_tools(srv)
                except Exception as e:
                    srv.error = str(e)
                    spawned.append({"name": srv.name, "ok": False, "error": srv.error})
                    continue
                # Register each tool with a closure that relays to this server
                for t in srv.tools:
                    prefixed = f"mcp_{srv.name}_{t['name']}"
                    def _make_fn(sname, tname):
                        def _fn(**kwargs):
                            return self.call_tool(sname, tname, kwargs)
                        return _fn
                    TOOLS[prefixed] = {
                        "spec": {
                            "type": "function",
                            "function": {
                                "name": prefixed,
                                "description": f"[MCP/{srv.name}] {t.get('description', t['name'])}",
                                "parameters": t.get("inputSchema", {"type": "object", "properties": {}}),
                            },
                        },
                        "fn": _make_fn(srv.name, t["name"]),
                    }
                spawned.append({"name": srv.name, "ok": True,
                                "tools": [t["name"] for t in srv.tools]})
                self.servers[srv.name] = srv
            else:
                spawned.append({"name": srv.name, "ok": False,
                                "error": f"transport not yet supported: {srv.transport}"})
        self.loaded = True
        return {"spawned": spawned, "skipped": skipped}

    def status(self) -> dict:
        return {
            "loaded": self.loaded,
            "servers": {
                name: {
                    "transport": s.transport,
                    "running": s.process is not None and s.process.poll() is None if s.process else False,
                    "tool_count": len(s.tools),
                    "tools": [t["name"] for t in s.tools],
                    "error": s.error,
                }
                for name, s in self.servers.items()
            },
        }


_registry: MCPRegistry | None = None


def registry() -> MCPRegistry:
    global _registry
    if _registry is None:
        _registry = MCPRegistry()
    return _registry

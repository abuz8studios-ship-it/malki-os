"""
Provenance Memory Router — MCP server.
========================================
Cross-agent cryptographically-signed memory with conflict detection and
a Rescue Auditor for human resolution of contradictions.

Exposes 8 tools to any MCP client (Claude Desktop, Cursor, Aider, Continue,
Windsurf, etc.):

  memory.write            add a signed fact
  memory.query            retrieve facts filtered by scope/entity/attribute
  memory.list_scopes      enumerate scope counts
  memory.get_fact         fetch by id
  memory.sign             compute a signature for client-side use
  memory.verify_chain     verify an agent's chain of provenance
  memory.conflicts        list unresolved conflicts for this tenant
  memory.resolve_conflict accept A / accept B / merge / drop

Install in Claude Desktop:
  %APPDATA%\\Claude\\claude_desktop_config.json
  {
    "mcpServers": {
      "provenance": {
        "command": "python",
        "args": ["E:\\\\ABU\\\\QADIR_CORE\\\\bridge\\\\memory_mcp_server.py"],
        "env": {"AGENT_ID": "claude-desktop", "TENANT_ID": "default"}
      }
    }
  }

Each client picks its own AGENT_ID (one of: claude-desktop, cursor, aider,
continue, windsurf, qadir-local, or custom). On first run, generate_keypair
is called for that AGENT_ID and a private key is stored in ~/.qadir/provenance/.
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path
from typing import Any

QADIR_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(QADIR_ROOT))

from core.provenance.identity  import (
    agent_identity, generate_keypair, sign_content, verify_signature,
    list_agents, touch, content_hash, register_agent,
)
from core.provenance.store     import store_singleton
from core.provenance.conflicts import detect_conflicts, resolve_conflict


AGENT_ID  = os.environ.get("AGENT_ID",  "claude-desktop")
TENANT_ID = os.environ.get("TENANT_ID", "default")

AUDIT_LOG  = Path(__file__).parent / "memory_mcp_audit.jsonl"
SERVER_LOG = Path(__file__).parent / "memory_mcp_server.log"


def _log(msg: str) -> None:
    try:
        with SERVER_LOG.open("a", encoding="utf-8") as f:
            f.write(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {msg}\n")
    except Exception:
        pass


def _audit(event: str, payload: dict) -> None:
    try:
        with AUDIT_LOG.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"ts": time.time(), "agent_id": AGENT_ID,
                               "event": event, **payload}, default=str) + "\n")
    except Exception:
        pass


# ─── Tool handlers ────────────────────────────────────────────────

def _handle_write(args: dict) -> dict:
    scope     = args.get("scope", "personal")
    entity    = args.get("entity", "")
    attribute = args.get("attribute", "")
    value     = args.get("value", "")
    session   = args.get("session_id", "")
    if not (entity and attribute and value):
        return {"error": "entity, attribute, value all required"}
    # Ensure agent is registered; auto-create local keypair on first use
    ident = agent_identity(AGENT_ID)
    if not ident:
        try:
            ident = generate_keypair(AGENT_ID, display=AGENT_ID)
            _audit("agent_bootstrapped", {"agent_id": AGENT_ID, "pubkey": ident.pubkey_hex})
        except Exception as e:
            return {"error": f"failed to bootstrap identity: {e}"}
    sha = content_hash(scope, entity, attribute, value)
    try:
        signature = sign_content(AGENT_ID, sha)
    except Exception as e:
        return {"error": f"signing failed: {e}"}
    try:
        fact = store_singleton().write(
            agent_id=AGENT_ID, tenant_id=TENANT_ID,
            scope=scope, entity=entity, attribute=attribute, value=value,
            signature=signature, session_id=session,
        )
        return {
            "ok": True, "id": fact.id, "content_sha": fact.content_sha,
            "signature": fact.signature, "chain_prev": fact.chain_prev,
            "conflict_id": fact.conflict_id,
        }
    except Exception as e:
        return {"error": str(e)}


def _handle_query(args: dict) -> dict:
    return {"facts": store_singleton().query(
        tenant_id=TENANT_ID,
        scope=args.get("scope"),
        entity=args.get("entity"),
        attribute=args.get("attribute"),
        include_superseded=bool(args.get("include_superseded", False)),
        limit=int(args.get("limit", 100)),
    )}


def _handle_list_scopes(_args: dict) -> dict:
    return {"scopes": store_singleton().list_scopes(TENANT_ID)}


def _handle_get_fact(args: dict) -> dict:
    f = store_singleton().get_fact(args.get("id", ""))
    return f or {"error": "not found"}


def _handle_sign(args: dict) -> dict:
    content = args.get("content", "")
    try:
        sig = sign_content(AGENT_ID, content)
        return {"agent_id": AGENT_ID, "signature": sig}
    except Exception as e:
        return {"error": str(e)}


def _handle_verify_chain(args: dict) -> dict:
    return store_singleton().verify_chain(args.get("agent_id", AGENT_ID))


def _handle_conflicts(_args: dict) -> dict:
    return {"conflicts": detect_conflicts(TENANT_ID, unresolved_only=True)}


def _handle_resolve_conflict(args: dict) -> dict:
    return resolve_conflict(
        conflict_id=args.get("conflict_id", ""),
        resolution=args.get("resolution", ""),
        winning_fact_id=args.get("winning_fact_id", ""),
        merged_value=args.get("merged_value", ""),
        operator_agent_id=AGENT_ID,
    )


TOOLS: dict[str, dict] = {
    "memory.write": {
        "description": "Write a signed memory fact (scope, entity, attribute, value).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "scope":     {"type": "string", "enum": ["ephemeral", "personal", "tenant", "global"]},
                "entity":    {"type": "string", "description": "The thing the fact is about"},
                "attribute": {"type": "string", "description": "The predicate"},
                "value":     {"type": "string", "description": "The object"},
                "session_id": {"type": "string"},
            },
            "required": ["entity", "attribute", "value"],
        },
        "run": _handle_write,
    },
    "memory.query": {
        "description": "Retrieve facts filtered by scope / entity / attribute.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "scope":     {"type": "string"},
                "entity":    {"type": "string"},
                "attribute": {"type": "string"},
                "include_superseded": {"type": "boolean", "default": False},
                "limit":     {"type": "integer", "default": 100},
            },
        },
        "run": _handle_query,
    },
    "memory.list_scopes": {
        "description": "Enumerate memory scopes and their fact counts.",
        "inputSchema": {"type": "object", "properties": {}},
        "run": _handle_list_scopes,
    },
    "memory.get_fact": {
        "description": "Fetch a specific fact by ID.",
        "inputSchema": {
            "type": "object",
            "properties": {"id": {"type": "string"}},
            "required": ["id"],
        },
        "run": _handle_get_fact,
    },
    "memory.sign": {
        "description": "Sign arbitrary content with the local agent's ed25519 key.",
        "inputSchema": {
            "type": "object",
            "properties": {"content": {"type": "string"}},
            "required": ["content"],
        },
        "run": _handle_sign,
    },
    "memory.verify_chain": {
        "description": "Verify the chain of provenance for an agent (default: self).",
        "inputSchema": {
            "type": "object",
            "properties": {"agent_id": {"type": "string"}},
        },
        "run": _handle_verify_chain,
    },
    "memory.conflicts": {
        "description": "List unresolved memory conflicts across agents for this tenant.",
        "inputSchema": {"type": "object", "properties": {}},
        "run": _handle_conflicts,
    },
    "memory.resolve_conflict": {
        "description": "Resolve a conflict: accept_a / accept_b / merge / drop.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "conflict_id":     {"type": "string"},
                "resolution":      {"type": "string",
                                    "enum": ["accept_a", "accept_b", "merge", "drop"]},
                "winning_fact_id": {"type": "string"},
                "merged_value":    {"type": "string"},
            },
            "required": ["conflict_id", "resolution"],
        },
        "run": _handle_resolve_conflict,
    },
}


# ─── JSON-RPC 2.0 over stdio ─────────────────────────────────────

SERVER_INFO = {"name": "provenance-memory-router", "version": "1.0.0"}
PROTOCOL_VERSION = "2024-11-05"


def _resp(req_id, result=None, error=None):
    msg = {"jsonrpc": "2.0", "id": req_id}
    if error is not None:
        msg["error"] = error
    else:
        msg["result"] = result
    return msg


def _handle(request: dict):
    method = request.get("method")
    req_id = request.get("id")
    params = request.get("params") or {}

    if method == "initialize":
        return _resp(req_id, {
            "protocolVersion": PROTOCOL_VERSION,
            "serverInfo": SERVER_INFO,
            "capabilities": {"tools": {"listChanged": False}},
        })

    if method == "notifications/initialized":
        _audit("initialized", {})
        return None

    if method == "tools/list":
        tools = [{"name": n, "description": t["description"], "inputSchema": t["inputSchema"]}
                 for n, t in TOOLS.items()]
        return _resp(req_id, {"tools": tools})

    if method == "tools/call":
        name = params.get("name", "")
        args = params.get("arguments") or {}
        _audit("tools/call", {"name": name, "args": args})
        tool = TOOLS.get(name)
        if not tool:
            return _resp(req_id, error={"code": -32601, "message": f"unknown tool: {name}"})
        try:
            result = tool["run"](args)
            is_error = isinstance(result, dict) and "error" in result
            return _resp(req_id, {
                "content": [{"type": "text", "text": json.dumps(result, default=str, indent=2)}],
                "isError": is_error,
            })
        except Exception as e:
            _audit("tools/call-error", {"name": name, "err": str(e)})
            return _resp(req_id, error={"code": -32000, "message": f"tool failed: {e}"})

    if method == "ping":
        return _resp(req_id, {})

    if req_id is not None:
        return _resp(req_id, error={"code": -32601, "message": f"method not found: {method}"})
    return None


def _stdio_loop():
    try:
        sys.stdin.reconfigure(encoding="utf-8", errors="replace")
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    _log(f"provenance mcp boot · agent_id={AGENT_ID} tenant_id={TENANT_ID} · {len(TOOLS)} tools")
    while True:
        line = sys.stdin.readline()
        if not line:
            _log("stdin closed"); return
        line = line.strip()
        if not line:
            continue
        try:
            request = json.loads(line)
        except json.JSONDecodeError as e:
            _log(f"json decode failed: {e}"); continue
        try:
            response = _handle(request)
        except Exception as e:
            _log(f"handler crash: {e}")
            response = _resp(request.get("id"), error={"code": -32603, "message": str(e)})
        if response is not None:
            sys.stdout.write(json.dumps(response, default=str) + "\n")
            sys.stdout.flush()


def main():
    try:
        _stdio_loop()
    except KeyboardInterrupt:
        _log("SIGINT clean exit")
    except Exception as e:
        _log(f"FATAL: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()

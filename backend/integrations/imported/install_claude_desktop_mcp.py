#!/usr/bin/env python
"""
Install the Qadir MCP server into Claude Desktop's config.

What it does:
  1. Locates %APPDATA%\Claude\claude_desktop_config.json
  2. Reads it (or creates a fresh one)
  3. Adds/updates the "qadir" entry under mcpServers
  4. Writes it back with a backup

After running, restart Claude Desktop. The 30 curated Qadir tools
become available in the tool picker.

Usage:
    python bridge/install_claude_desktop_mcp.py            # install curated
    python bridge/install_claude_desktop_mcp.py --all      # expose all 65 tools
    python bridge/install_claude_desktop_mcp.py --uninstall
    python bridge/install_claude_desktop_mcp.py --verify   # check config only
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import time
from pathlib import Path

CONFIG_PATH = Path(os.environ.get("APPDATA", "")) / "Claude" / "claude_desktop_config.json"
SERVER_PATH = Path(__file__).resolve().parent / "qadir_mcp_server.py"
PYTHON_EXE  = sys.executable


def _load() -> dict:
    if not CONFIG_PATH.exists():
        return {"mcpServers": {}}
    try:
        return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    except Exception as e:
        print(f"⚠️  Existing config unreadable ({e}); starting fresh.")
        return {"mcpServers": {}}


def _save(cfg: dict) -> None:
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    if CONFIG_PATH.exists():
        backup = CONFIG_PATH.with_suffix(f".json.bak-{int(time.time())}")
        shutil.copy2(CONFIG_PATH, backup)
        print(f"  backup → {backup}")
    CONFIG_PATH.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    print(f"  wrote → {CONFIG_PATH}")


def install(expose_all: bool) -> None:
    cfg = _load()
    cfg.setdefault("mcpServers", {})
    entry = {
        "command": PYTHON_EXE,
        "args": [str(SERVER_PATH)],
    }
    if expose_all:
        entry["env"] = {"MCP_EXPOSE_ALL": "1"}
    cfg["mcpServers"]["qadir"] = entry
    _save(cfg)
    print("\n✅ Qadir MCP installed into Claude Desktop.")
    print("   Restart Claude Desktop. Then in a chat, try:")
    print("     \"Open https://example.com and read the title\"")
    print("   Claude should call qadir.browser_navigate + browser_read.")
    print(f"\n   Tools exposed: {'ALL 65' if expose_all else 'CURATED 30'}")
    print(f"   Server:        {SERVER_PATH}")
    print(f"   Python:        {PYTHON_EXE}")


def uninstall() -> None:
    cfg = _load()
    if "qadir" in cfg.get("mcpServers", {}):
        del cfg["mcpServers"]["qadir"]
        _save(cfg)
        print("✅ Qadir removed from Claude Desktop config.")
    else:
        print("ℹ️  No qadir entry found.")


def verify() -> None:
    cfg = _load()
    q = cfg.get("mcpServers", {}).get("qadir")
    if not q:
        print("❌ Qadir NOT installed in Claude Desktop config.")
        sys.exit(1)
    print(f"✅ Installed:   {CONFIG_PATH}")
    print(f"   command:    {q.get('command')}")
    print(f"   args:       {q.get('args')}")
    print(f"   env:        {q.get('env', {})}")
    if not SERVER_PATH.exists():
        print(f"❌ Server script missing: {SERVER_PATH}")
        sys.exit(2)
    print(f"✅ Server script exists: {SERVER_PATH}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--all",       action="store_true", help="Expose all 65 tools (default: 30 curated)")
    ap.add_argument("--uninstall", action="store_true")
    ap.add_argument("--verify",    action="store_true")
    args = ap.parse_args()
    if args.uninstall:
        uninstall()
    elif args.verify:
        verify()
    else:
        install(expose_all=args.all)


if __name__ == "__main__":
    main()

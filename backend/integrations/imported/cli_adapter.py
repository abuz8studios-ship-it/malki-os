"""Generic CLI-as-provider adapter.

One adapter, many lanes. Each lane is a CLIProvider describing how to invoke
a command-line AI tool that authenticates via its own OAuth login (claude,
codex, gemini, etc.) — we never pass API keys through this path.

Design choices:
  - subprocess with explicit timeout; no shell=True anywhere
  - prompt can go via args ({prompt} template) or stdin
  - output parsed as raw stdout, top-level JSON, or stream-json (last result)
  - health check is `which` + optional `--version` with a short timeout
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
from dataclasses import dataclass, field
from typing import Any


@dataclass
class CLIProvider:
    name: str
    binary: str
    args: list[str] = field(default_factory=list)
    stdin_prompt: bool = False
    timeout_s: int = 180
    parse: str = "raw"           # raw | json | stream_json
    json_key: str | None = None  # for parse=json, pluck this from top-level dict
    env: dict[str, str] = field(default_factory=dict)
    version_args: list[str] | None = None
    login_hint: str = ""
    cwd: str | None = None
    notes: str = ""

    def render_args(self, prompt: str, extras: dict[str, str] | None = None) -> list[str]:
        ctx = {"prompt": prompt, **(extras or {})}
        out: list[str] = []
        for a in self.args:
            try:
                out.append(a.format(**ctx))
            except KeyError:
                out.append(a)
        return out


@dataclass
class CLIResult:
    ok: bool
    text: str
    raw_stdout: str = ""
    raw_stderr: str = ""
    returncode: int = 0
    duration_s: float = 0.0
    error: str | None = None


def _resolve_binary(p: CLIProvider) -> str | None:
    # Absolute / relative path wins if it's executable.
    if os.sep in p.binary or "/" in p.binary:
        return p.binary if os.path.isfile(p.binary) else None
    return shutil.which(p.binary)


def detect(p: CLIProvider) -> dict[str, Any]:
    """Cheap health check — presence + optional --version."""
    path = _resolve_binary(p)
    if not path:
        return {
            "name": p.name, "available": False, "binary": p.binary,
            "detail": "not on PATH", "login_hint": p.login_hint,
        }

    version: str | None = None
    if p.version_args:
        try:
            proc = subprocess.run(
                [path, *p.version_args],
                capture_output=True, text=True, timeout=5,
                env={**os.environ, **p.env},
            )
            out = (proc.stdout or proc.stderr).strip().splitlines()
            version = out[0] if out else None
        except Exception:
            version = None

    return {
        "name": p.name, "available": True, "binary": path,
        "detail": version or "installed",
        "login_hint": p.login_hint,
    }


def _parse(output: str, p: CLIProvider) -> str:
    if p.parse == "raw":
        return output.strip()
    if p.parse == "json":
        try:
            data = json.loads(output)
        except json.JSONDecodeError:
            return output.strip()
        if isinstance(data, dict) and p.json_key and p.json_key in data:
            val = data[p.json_key]
            return val if isinstance(val, str) else json.dumps(val, indent=2)
        return output.strip()
    if p.parse == "stream_json":
        # Each line is a JSON object; the last 'result' line holds the final text.
        last_text = ""
        for line in output.splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(obj, dict):
                # Claude CLI emits {"type":"result","result":"..."} as the final line.
                if obj.get("type") == "result" and "result" in obj:
                    last_text = obj["result"]
                elif "text" in obj:
                    last_text = obj["text"]
        return last_text or output.strip()
    return output.strip()


def run(p: CLIProvider, prompt: str, extras: dict[str, str] | None = None) -> CLIResult:
    path = _resolve_binary(p)
    if not path:
        return CLIResult(ok=False, text="", error=f"{p.binary} not installed")

    argv = [path, *p.render_args(prompt, extras)]
    stdin_data: str | None = prompt if p.stdin_prompt else None
    env = {**os.environ, **p.env}
    started = time.time()
    try:
        proc = subprocess.run(
            argv,
            input=stdin_data,
            capture_output=True,
            text=True,
            timeout=p.timeout_s,
            env=env,
            cwd=p.cwd,
        )
    except subprocess.TimeoutExpired as e:
        return CLIResult(
            ok=False, text="", raw_stdout=e.stdout or "", raw_stderr=e.stderr or "",
            error=f"timeout after {p.timeout_s}s", duration_s=time.time() - started,
        )
    except FileNotFoundError:
        return CLIResult(ok=False, text="", error=f"{p.binary} not found")
    except Exception as e:
        return CLIResult(ok=False, text="", error=f"{type(e).__name__}: {e}",
                         duration_s=time.time() - started)

    duration = time.time() - started
    if proc.returncode != 0:
        return CLIResult(
            ok=False, text="", raw_stdout=proc.stdout, raw_stderr=proc.stderr,
            returncode=proc.returncode, duration_s=duration,
            error=(proc.stderr.strip().splitlines() or ["nonzero exit"])[-1][:500],
        )
    return CLIResult(
        ok=True, text=_parse(proc.stdout, p),
        raw_stdout=proc.stdout, raw_stderr=proc.stderr,
        returncode=0, duration_s=duration,
    )

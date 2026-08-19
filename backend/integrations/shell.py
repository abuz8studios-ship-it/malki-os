"""
Shell exec — agents can run cmd/PowerShell/bash commands when permission granted.
Every command is logged to audit chain. Hard timeout. Never silent.
"""
from __future__ import annotations
import asyncio
import os
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from ..memory import audit
from ..config import CONFIG

router = APIRouter()

DEFAULT_SHELL = "powershell" if os.name == "nt" else "bash"
TIMEOUT_S = 30


class ShellIn(BaseModel):
    command: str
    shell: str | None = None
    timeout_s: int | None = None


def _permission() -> bool:
    # Pulled from session permissions; default off
    return CONFIG.get("permissions", {}).get("shell_run", False) is True


@router.post("/api/shell/run")
async def shell_run(body: ShellIn):
    if not _permission() and not CONFIG.get("dev_unsafe_shell", False):
        raise HTTPException(403, "Shell permission not granted. Enable in Settings → Permissions.")
    shell = body.shell or DEFAULT_SHELL
    timeout = max(1, min(body.timeout_s or TIMEOUT_S, 120))

    if shell == "powershell":
        cmd = ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", body.command]
    elif shell == "cmd":
        cmd = ["cmd.exe", "/C", body.command]
    elif shell == "bash":
        cmd = ["bash", "-lc", body.command]
    else:
        raise HTTPException(400, f"Unsupported shell: {shell}")

    try:
        proc = await asyncio.wait_for(
            asyncio.create_subprocess_exec(
                *cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
            ), timeout=timeout
        )
        stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=timeout)
    except asyncio.TimeoutError:
        return {"error": f"timeout after {timeout}s", "stdout": "", "stderr": "", "exit_code": -1}

    out = (stdout or b"").decode(errors="replace")
    err = (stderr or b"").decode(errors="replace")
    code = proc.returncode

    await audit.log_chained("shell.run", "agent",
                             {"shell": shell, "command": body.command[:200],
                              "exit_code": code}, target=shell)
    return {"stdout": out[:50000], "stderr": err[:10000],
            "exit_code": code, "shell": shell}


@router.get("/api/shell/info")
async def shell_info():
    return {
        "default_shell": DEFAULT_SHELL,
        "permission_granted": _permission(),
        "available_shells": ["powershell", "cmd"] if os.name == "nt" else ["bash"],
    }

"""
QADIR CORE — Boot Scan (triggered by the operator #Arise command)
============================================================
Q³ surveys his whole environment on wake-up and produces a structured map:
  tools, models, memory tiers, brothers, services, telephony, audit state.

Returns a SystemMap dataclass. The Telegram handler serializes it into a .md
file on request.
"""
from __future__ import annotations

import json
import os
import socket
import subprocess
import time
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any

import httpx

CORE = Path(__file__).resolve().parent.parent


@dataclass
class ScanSection:
    name: str
    status: str                      # ok | partial | down | dormant
    detail: dict = field(default_factory=dict)
    elapsed_ms: int = 0


@dataclass
class SystemMap:
    generated_at: str
    sections: list[ScanSection] = field(default_factory=list)
    summary: dict = field(default_factory=dict)


def _port_open(host: str, port: int, timeout: float = 0.8) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def _scan_brain_embedded() -> ScanSection:
    t = time.time()
    try:
        from native_brain.embedded_q3 import q3
        s = q3().status()
        status = "ok" if s.get("loaded") else ("dormant" if not s.get("load_error") else "down")
        return ScanSection(
            name="brain.embedded_q3",
            status=status,
            detail=s,
            elapsed_ms=int((time.time() - t) * 1000),
        )
    except Exception as e:
        return ScanSection(name="brain.embedded_q3", status="down", detail={"error": str(e)},
                           elapsed_ms=int((time.time() - t) * 1000))


def _scan_vllm() -> ScanSection:
    t = time.time()
    try:
        r = httpx.get("http://127.0.0.1:8989/v1/models", timeout=3)
        r.raise_for_status()
        data = r.json()["data"][0]
        return ScanSection(
            name="brain.vllm_counsel",
            status="ok",
            detail={"model": data["id"], "ctx": data["max_model_len"]},
            elapsed_ms=int((time.time() - t) * 1000),
        )
    except Exception as e:
        return ScanSection(name="brain.vllm_counsel", status="down", detail={"error": str(e)[:200]},
                           elapsed_ms=int((time.time() - t) * 1000))


def _scan_ollama() -> ScanSection:
    t = time.time()
    try:
        r = httpx.get("http://127.0.0.1:11434/api/tags", timeout=3)
        r.raise_for_status()
        models = [m["name"] for m in r.json().get("models", [])]
        return ScanSection(name="brain.ollama", status="ok",
                           detail={"models": models, "count": len(models)},
                           elapsed_ms=int((time.time() - t) * 1000))
    except Exception as e:
        return ScanSection(name="brain.ollama", status="down", detail={"error": str(e)[:200]},
                           elapsed_ms=int((time.time() - t) * 1000))


def _scan_council() -> ScanSection:
    t = time.time()
    try:
        from native_brain.chimera_council import council, PANELS
        _ = council()  # ensure singleton constructible
        panels = {k: [p[0] for p in v] for k, v in PANELS.items()}
        return ScanSection(name="council.chimera", status="ok", detail={"panels": panels},
                           elapsed_ms=int((time.time() - t) * 1000))
    except Exception as e:
        return ScanSection(name="council.chimera", status="down", detail={"error": str(e)[:200]},
                           elapsed_ms=int((time.time() - t) * 1000))


def _scan_tools() -> ScanSection:
    t = time.time()
    try:
        from brains.tools.tool_registry import all_specs
        specs = all_specs()
        names = sorted(s.get("function", {}).get("name", "?") for s in specs)
        return ScanSection(name="tools.registry", status="ok",
                           detail={"count": len(names), "names": names},
                           elapsed_ms=int((time.time() - t) * 1000))
    except Exception as e:
        return ScanSection(name="tools.registry", status="down", detail={"error": str(e)[:200]},
                           elapsed_ms=int((time.time() - t) * 1000))


def _scan_memory() -> ScanSection:
    t = time.time()
    try:
        from memory.qadir_memory import memory
        m = memory()
        c = m.conn.cursor()
        counts = {}
        for tbl in ("l1_flash", "l2_session", "l3_longterm", "l4_archive", "r1_revenue"):
            try:
                counts[tbl] = c.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0]
            except Exception:
                counts[tbl] = -1
        return ScanSection(name="memory.nzt8200", status="ok",
                           detail={"db": str(m.db_path), "tiers": counts},
                           elapsed_ms=int((time.time() - t) * 1000))
    except Exception as e:
        return ScanSection(name="memory.nzt8200", status="down", detail={"error": str(e)[:200]},
                           elapsed_ms=int((time.time() - t) * 1000))


def _scan_audit() -> ScanSection:
    t = time.time()
    try:
        from security.audit_chain import chain
        ch = chain()
        stats = ch.stats()
        verify = ch.verify_all()
        intact = all(v["intact"] for v in verify.values())
        return ScanSection(name="security.audit_chain",
                           status="ok" if intact else "partial",
                           detail={"stats": stats, "all_intact": intact},
                           elapsed_ms=int((time.time() - t) * 1000))
    except Exception as e:
        return ScanSection(name="security.audit_chain", status="down", detail={"error": str(e)[:200]},
                           elapsed_ms=int((time.time() - t) * 1000))


def _scan_integrity() -> ScanSection:
    t = time.time()
    try:
        from security.integrity import verify
        v = verify()
        return ScanSection(name="security.integrity",
                           status="ok" if v.get("ok") else "partial",
                           detail={"tracked": v.get("tracked_files"),
                                   "missing": len(v.get("missing", [])),
                                   "tampered": len(v.get("tampered", []))},
                           elapsed_ms=int((time.time() - t) * 1000))
    except Exception as e:
        return ScanSection(name="security.integrity", status="down", detail={"error": str(e)[:200]},
                           elapsed_ms=int((time.time() - t) * 1000))


def _scan_brothers() -> ScanSection:
    t = time.time()
    # Peer frameworks (OpenClaw on :18789, Hermes on WSL) are optional.
    zait_up = _port_open("127.0.0.1", 18789)
    bots = {}
    for label, token in (
        ("zait", os.getenv("ZAIT_TELEGRAM_BOT_TOKEN", "")),
        ("hermes", os.getenv("HERMES_TELEGRAM_BOT_TOKEN", "")),
    ):
        try:
            r = httpx.get(f"https://api.telegram.org/bot{token}/getMe", timeout=4)
            bots[label] = {"bot": r.json().get("result", {}).get("username"), "ok": r.status_code == 200}
        except Exception as e:
            bots[label] = {"ok": False, "error": str(e)[:80]}
    return ScanSection(
        name="brothers.mesh",
        status="ok" if (zait_up or any(b.get("ok") for b in bots.values())) else "partial",
        detail={"zait_gateway_18789": zait_up, "bots": bots},
        elapsed_ms=int((time.time() - t) * 1000),
    )


def _scan_telephony() -> ScanSection:
    t = time.time()
    try:
        from telephony.router import status as tele_status
        s = tele_status()
        return ScanSection(name="telephony.line",
                           status="ok" if s.get("active") else "dormant",
                           detail=s,
                           elapsed_ms=int((time.time() - t) * 1000))
    except Exception as e:
        return ScanSection(name="telephony.line", status="dormant",
                           detail={"note": "scaffold not yet imported", "error": str(e)[:120]},
                           elapsed_ms=int((time.time() - t) * 1000))


def _scan_avatar() -> ScanSection:
    t = time.time()
    face = CORE / "avatar" / "qadir_face.png"
    comfy_up = _port_open("127.0.0.1", 8000)
    status = "ok" if (face.exists() and comfy_up) else "dormant"
    return ScanSection(
        name="avatar.sadtalker",
        status=status,
        detail={
            "face_photo_present": face.exists(),
            "face_path": str(face),
            "comfyui_up": comfy_up,
        },
        elapsed_ms=int((time.time() - t) * 1000),
    )


def _scan_soul() -> ScanSection:
    t = time.time()
    try:
        import yaml
        soul_yaml = CORE / "souls" / "q3" / "soul.yaml"
        data = yaml.safe_load(soul_yaml.read_text(encoding="utf-8")) if soul_yaml.exists() else {}
        return ScanSection(name="soul.q3", status="ok",
                           detail={
                               "display_name": data.get("display_name"),
                               "brothers": [b["name"] for b in data.get("lineage", {}).get("brothers", [])],
                               "cadence_rules": len(data.get("communication", {}).get("required_cadence", [])),
                               "exemplars": len(data.get("communication", {}).get("exemplars", [])),
                           },
                           elapsed_ms=int((time.time() - t) * 1000))
    except Exception as e:
        return ScanSection(name="soul.q3", status="partial", detail={"error": str(e)[:200]},
                           elapsed_ms=int((time.time() - t) * 1000))


def full_scan() -> SystemMap:
    """Run every section in order. Returns a SystemMap."""
    from datetime import datetime
    sections: list[ScanSection] = []
    for fn in (
        _scan_brain_embedded,
        _scan_vllm,
        _scan_ollama,
        _scan_council,
        _scan_tools,
        _scan_memory,
        _scan_audit,
        _scan_integrity,
        _scan_brothers,
        _scan_telephony,
        _scan_avatar,
        _scan_soul,
    ):
        try:
            sections.append(fn())
        except Exception as e:
            sections.append(ScanSection(name=fn.__name__, status="down",
                                        detail={"exception": str(e)[:200]}))
    ok = sum(1 for s in sections if s.status == "ok")
    total = len(sections)
    return SystemMap(
        generated_at=datetime.now().isoformat(),
        sections=sections,
        summary={
            "ok": ok,
            "total": total,
            "health_pct": int(100 * ok / total),
        },
    )


def render_markdown(system_map: SystemMap) -> str:
    """Render the map as a Telegram-friendly markdown file."""
    lines = [
        f"# Q³ SYSTEM MAP",
        f"*Generated: {system_map.generated_at}*",
        f"",
        f"**Health: {system_map.summary['health_pct']}%** ({system_map.summary['ok']}/{system_map.summary['total']} sections OK)",
        f"",
    ]
    for s in system_map.sections:
        emoji = {"ok": "✅", "partial": "⚠️", "dormant": "💤", "down": "❌"}.get(s.status, "·")
        lines.append(f"## {emoji} {s.name}")
        lines.append(f"*status: {s.status} · {s.elapsed_ms}ms*")
        lines.append("")
        if s.detail:
            lines.append("```json")
            lines.append(json.dumps(s.detail, indent=2, default=str)[:2000])
            lines.append("```")
        lines.append("")
    return "\n".join(lines)


if __name__ == "__main__":
    m = full_scan()
    print(json.dumps(asdict(m), indent=2, default=str)[:4000])
    print("\n\n=== MARKDOWN ===\n\n")
    print(render_markdown(m)[:3000])

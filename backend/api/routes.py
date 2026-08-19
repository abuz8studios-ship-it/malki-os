"""All 18 API endpoints."""
from __future__ import annotations
import json
import time
import uuid
from typing import Optional
from fastapi import APIRouter, Query, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from ..loop.core import run as loop_run
from ..loop.executor import stream as exec_stream
from ..loop import perceive as _perceive
from ..loop import planner as _planner
from ..memory import retriever, l2_facts, l3_messages, audit
from ..memory.db import conn, SESSION_DB
from ..agents.registry import REGISTRY
from ..agents.elo import get_scores
from ..cost_engine.tracker import TRACKER
from ..router import hardware
from ..router.llm_client import PRICING
from ..router.model_router import ROUTING
from ..constitution.conscience import CONSCIENCE
from ..config import CONFIG, update as update_config
from .ws import BUS

router = APIRouter()

START_TIME = time.time()


# === 1. /health ===
@router.get("/health")
async def health():
    hw = await hardware.scan()
    return {
        "status": "ok",
        "uptime_s": int(time.time() - START_TIME),
        "version": CONFIG["version"],
        "tier": CONFIG.get("tier", "free"),
        "gpu_detected": hw["gpu"]["detected"],
        "ollama_alive": hw["ollama_alive"],
        "vllm_alive": hw["vllm_alive"],
        "internet": hw["internet"],
        "model_status": "ready" if hw["ollama_alive"] else "no_local_model",
    }


# === 2. POST /api/chat ===
class ChatIn(BaseModel):
    message: str
    conversation_id: Optional[str] = None


@router.post("/api/chat")
async def chat(body: ChatIn):
    sess = await _current_session()
    result = await loop_run(body.message, sess, event_bus=BUS,
                            conversation_id=body.conversation_id)
    return {
        "response": result.response,
        "cost_usd": result.cost_usd,
        "model_used": result.model_used,
        "agent_id": result.agent_id,
        "conversation_id": result.conversation_id,
        "blocked": result.blocked,
        "gated": result.gated,
        "reason": result.reason,
        "task_id": result.task_id,
        "trace": result.trace,
    }


# === 3. GET /api/chat/stream — SSE ===
@router.get("/api/chat/stream")
async def chat_stream(message: str = Query(...),
                      conversation_id: Optional[str] = None):
    """SSE — streams the executor output token by token."""
    sess = await _current_session()
    perception = await _perceive.perceive(message)
    ctx = await retriever.pull(message)
    plan = await _planner.create(perception, ctx, TRACKER.budget_remaining())
    ctx_str = retriever.render_context(ctx)

    async def gen():
        yield f"data: {json.dumps({'type':'start','model':plan.model_key,'agent':plan.agent_id})}\n\n"
        full = ""
        async for chunk in exec_stream(plan, ctx_str, message):
            full += chunk
            yield f"data: {json.dumps({'type':'token','content':chunk})}\n\n"
        # Persist after stream ends
        conv_id = conversation_id or l3_messages.new_conversation_id()
        await l3_messages.store(conv_id, "user", message)
        await l3_messages.store(conv_id, "assistant", full,
                                 agent_id=plan.agent_id,
                                 model_used=plan.model_key)
        yield f"data: {json.dumps({'type':'done','conversation_id':conv_id})}\n\n"

    return StreamingResponse(gen(), media_type="text/event-stream")


# === 4. GET /api/session ===
async def _current_session() -> dict:
    async with conn(SESSION_DB) as db:
        db.row_factory = lambda c, r: {d[0]: r[i] for i, d in enumerate(c.description)}
        cur = await db.execute(
            "SELECT * FROM sessions ORDER BY last_active DESC LIMIT 1"
        )
        row = await cur.fetchone()
        return dict(row) if row else {}


@router.get("/api/session")
async def get_session():
    return await _current_session()


# === 5. POST /api/session ===
class SessionPatch(BaseModel):
    state_json: Optional[dict] = None
    panel_layout: Optional[dict] = None
    active_persona: Optional[str] = None
    active_conversation_id: Optional[str] = None


@router.post("/api/session")
async def save_session(patch: SessionPatch):
    sess = await _current_session()
    if not sess:
        raise HTTPException(404, "No session — onboard first")
    async with conn(SESSION_DB) as db:
        sets = ["last_active = datetime('now')"]
        args = []
        if patch.state_json is not None:
            sets.append("state_json = ?")
            args.append(json.dumps(patch.state_json))
        if patch.panel_layout is not None:
            sets.append("panel_layout = ?")
            args.append(json.dumps(patch.panel_layout))
        if patch.active_persona is not None:
            sets.append("active_persona = ?"); args.append(patch.active_persona)
        if patch.active_conversation_id is not None:
            sets.append("active_conversation_id = ?")
            args.append(patch.active_conversation_id)
        args.append(sess["id"])
        await db.execute(f"UPDATE sessions SET {', '.join(sets)} WHERE id = ?", args)
        await db.commit()
    return {"saved": True}


# === 6. POST /api/onboarding ===
class OnboardingIn(BaseModel):
    user_name: str
    mission: Optional[str] = ""
    goals: Optional[str] = ""
    permissions: Optional[dict] = None
    api_keys: Optional[dict] = None
    privacy_mode: bool = False


@router.post("/api/onboarding")
async def onboarding(body: OnboardingIn):
    sid = uuid.uuid4().hex
    async with conn(SESSION_DB) as db:
        await db.execute(
            """INSERT INTO sessions(id, user_name, user_mission)
               VALUES (?, ?, ?)""",
            (sid, body.user_name, body.mission)
        )
        await db.execute(
            """INSERT INTO onboarding(session_id, user_name, mission, goals,
                                       permissions, api_keys, privacy_mode)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (sid, body.user_name, body.mission, body.goals,
             json.dumps(body.permissions or {}),
             json.dumps(body.api_keys or {}),
             1 if body.privacy_mode else 0)
        )
        await db.commit()

    # Seed L2 facts
    await l2_facts.write("user_profile", "name", body.user_name, source="onboarding")
    if body.mission:
        await l2_facts.write("user_profile", "mission", body.mission, source="onboarding")
    if body.goals:
        await l2_facts.write("active_goals", "initial", body.goals, source="onboarding")

    # Apply API keys + privacy
    if body.api_keys:
        patch_models = {}
        for k, v in body.api_keys.items():
            if v and k in CONFIG["models"]:
                patch_models[k] = {**CONFIG["models"][k], "key": v, "enabled": True}
        update_config({"models": {**CONFIG["models"], **patch_models}})
    update_config({"privacy_mode": body.privacy_mode})

    await audit.log_chained("onboarding.complete", body.user_name,
                             {"mission": body.mission}, target=sid)
    return {"session_id": sid, "ok": True}


# === 7. GET /api/memory/facts ===
@router.get("/api/memory/facts")
async def get_facts(category: Optional[str] = None,
                    key: Optional[str] = None,
                    q: Optional[str] = None,
                    limit: int = 50):
    return await l2_facts.query(category=category, key=key, q=q, limit=limit)


# === 8. POST /api/memory/facts ===
class FactIn(BaseModel):
    category: str
    key: str
    value: str
    confidence: float = 1.0
    source: str = "user"


@router.post("/api/memory/facts")
async def post_fact(body: FactIn):
    fid = await l2_facts.write(body.category, body.key, body.value,
                                 body.confidence, body.source)
    await audit.log_chained("memory.write", "user",
                             {"category": body.category, "key": body.key})
    return {"id": fid, "ok": True}


# === 9. GET /api/messages ===
@router.get("/api/messages")
async def get_messages(conversation_id: Optional[str] = None,
                       q: Optional[str] = None,
                       limit: int = 100):
    if q:
        return await l3_messages.search_fts5(q, limit=limit)
    if conversation_id:
        return await l3_messages.get_conversation(conversation_id, limit=limit)
    return []


# === 10. GET /api/agents ===
@router.get("/api/agents")
async def get_agents():
    agents = REGISTRY.list_all()
    scores = await get_scores()
    by_id = {}
    for s in scores:
        by_id.setdefault(s["agent_id"], {})[s["task_type"]] = s["elo_score"]
    for a in agents:
        a["elo_scores"] = by_id.get(a["id"], {})
    return agents


# === 11. POST /api/agents/spawn ===
class SpawnIn(BaseModel):
    agent_id: str
    task: str


@router.post("/api/agents/spawn")
async def spawn_agent(body: SpawnIn):
    sess = await _current_session()
    result = await loop_run(body.task, sess, event_bus=BUS)
    return {"task_id": result.task_id or result.conversation_id,
            "response": result.response,
            "cost_usd": result.cost_usd}


# === 12. GET /api/cost ===
@router.get("/api/cost")
async def get_cost():
    return TRACKER.snapshot()


# === 13. POST /api/cost/budget ===
class BudgetIn(BaseModel):
    daily_budget_usd: float


@router.post("/api/cost/budget")
async def set_budget(body: BudgetIn):
    update_config({"daily_budget_usd": body.daily_budget_usd})
    return {"ok": True, "daily_budget_usd": body.daily_budget_usd}


# === 14. GET /api/system/scan ===
@router.get("/api/system/scan")
async def system_scan():
    return await hardware.scan()


# === 15. GET /api/models ===
@router.get("/api/models")
async def get_models():
    out = []
    for key, (in_p, out_p) in PRICING.items():
        prov = key.split("_")[0]
        cfg = CONFIG["models"].get(prov, {})
        out.append({
            "key": key,
            "provider": prov,
            "input_cost_per_m": in_p,
            "output_cost_per_m": out_p,
            "enabled": cfg.get("enabled", True if prov in ("ollama", "vllm") else False),
        })
    return {"models": out, "routing": ROUTING}


# === 16. POST /api/models/route ===
class RouteOverride(BaseModel):
    task_type: str
    model_key: str


@router.post("/api/models/route")
async def override_route(body: RouteOverride):
    ROUTING[body.task_type] = body.model_key
    return {"ok": True, "routing": ROUTING}


# === 17. GET /api/audit ===
@router.get("/api/audit")
async def get_audit(limit: int = 100):
    return await audit.query(limit=limit)


# === 18. GET /api/constitution/status ===
@router.get("/api/constitution/status")
async def constitution_status():
    return {
        "status": CONSCIENCE.status,
        "recent_flags": CONSCIENCE.recent_flags[-20:],
    }


# === WS /ws/events ===
@router.websocket("/ws/events")
async def ws_events(ws: WebSocket):
    await BUS.connect(ws)
    try:
        while True:
            await ws.receive_text()
    except WebSocketDisconnect:
        await BUS.disconnect(ws)
    except Exception:
        await BUS.disconnect(ws)


# === /api/personas ===
from ..agents.personas import list_all as _list_personas, get as _get_persona

@router.get("/api/personas")
async def get_personas():
    return _list_personas()

@router.get("/api/personas/{persona_id}")
async def get_persona_one(persona_id: str):
    p = _get_persona(persona_id)
    return {"id": p.id, "name": p.name, "role": p.role,
            "voice": p.voice, "system_prompt": p.system_prompt}


# === Boot scan + integrations status (imported from ABUZ8_AGENT_OS) ===
@router.get("/api/system/boot-scan")
async def boot_scan():
    """Comprehensive system survey — Ollama, vLLM, GPUs, MCP servers, brothers, audit."""
    try:
        from ..integrations.imported import boot_scan as _bs
        # Older boot_scan returns SystemMap dataclass — adapt
        import asyncio, inspect
        if hasattr(_bs, "run_boot_scan"):
            fn = _bs.run_boot_scan
            res = await fn() if inspect.iscoroutinefunction(fn) else fn()
        else:
            return {"ok": False, "error": "boot_scan has no run_boot_scan() — using simpler hardware scan"}
        # Convert dataclass to dict
        if hasattr(res, "__dict__"):
            from dataclasses import asdict
            return {"ok": True, "scan": asdict(res)}
        return {"ok": True, "scan": res}
    except Exception as e:
        return {"ok": False, "error": str(e)}


@router.get("/api/integrations/status")
async def integrations_status():
    """Which connectors are wired in this build — useful for the Connections page badges."""
    from pathlib import Path
    base = Path(__file__).resolve().parent.parent / "integrations" / "imported"
    return {
        "google_oauth_client_baked_in": (base / "google_oauth_client.json").exists(),
        "claude_desktop_bridge": (base / "claude_desktop_bridge.py").exists(),
        "qadir_mcp_server":     (base / "qadir_mcp_server.py").exists(),
        "memory_mcp_server":    (base / "memory_mcp_server.py").exists(),
        "boot_scan":            (base / "boot_scan.py").exists(),
        "hermes_google_oauth":  (base / "hermes_google_oauth.py").exists(),
        "hermes_shell_hooks":   (base / "hermes_shell_hooks.py").exists(),
        "cli_adapter":          (base / "cli_adapter.py").exists(),
        "imported_loc": 3879,
    }


@router.get("/api/integrations/autodetect")
async def autodetect_existing_keys():
    """Scans ~/.hermes/.env + ~/.openclaw + Claude Desktop config and reports what's available."""
    from ..integrations.key_autodetect import detect_all
    keys, oauth = detect_all()
    return {
        "providers_with_keys": sorted(keys.keys()),
        "key_count": len(keys),
        "oauth_services": oauth,
    }


@router.get("/api/integrations/openclaw")
async def openclaw_status():
    """Full inventory of what OpenClaw + Codex have already connected."""
    from ..integrations.openclaw_loader import comprehensive_status
    return comprehensive_status()

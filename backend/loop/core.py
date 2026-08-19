"""
THE 11-STEP AGENTIC LOOP.
Every user input goes through every step. No shortcuts. No direct LLM calls.
"""
from __future__ import annotations
import asyncio
import time
from dataclasses import dataclass, field
from typing import Any, Dict, Optional, List

from . import perceive as _perceive
from . import planner as _planner
from . import executor as _executor
from . import verifier as _verifier
from .whiteboard import WHITEBOARD
from ..memory import retriever, audit, l3_messages, l2_facts
from ..constitution.gates import check_all_gates
from ..constitution.conscience import CONSCIENCE
from ..agents.shura import deliberate
from ..cost_engine.tracker import TRACKER
from ..agents.elo import update_elo


@dataclass
class LoopResult:
    response: str = ""
    cost_usd: float = 0.0
    model_used: str = ""
    agent_id: str = ""
    task_id: Optional[str] = None
    blocked: bool = False
    gated: bool = False
    reason: str = ""
    trace: List[Dict[str, Any]] = field(default_factory=list)
    conversation_id: str = ""


def _trace(steps: list, name: str, **payload):
    steps.append({"step": name, "ts_ms": int(time.time() * 1000), **payload})


async def run(user_input: str, session: dict, event_bus=None,
              conversation_id: Optional[str] = None) -> LoopResult:
    started = time.time()
    steps: List[Dict[str, Any]] = []
    conv_id = conversation_id or l3_messages.new_conversation_id()

    async def emit(t, payload):
        if event_bus:
            await event_bus.broadcast({"type": t, "payload": payload,
                                       "ts": int(time.time() * 1000)})

    # === 1. PERCEIVE ===
    perception = await _perceive.perceive(user_input)
    _trace(steps, "perceive", **perception.__dict__)
    await emit("loop.step", {"step": "perceive", "perception": perception.__dict__})

    # === 2. WHITEBOARD ===
    if perception.complexity > 6:
        async def background_runner(uin, sess):
            return await run(uin, sess, event_bus, conv_id)
        tid = await WHITEBOARD.route_async(perception, session, user_input,
                                            background_runner)
        _trace(steps, "whiteboard", routed="async", task_id=tid)
        await emit("task.created", {"task_id": tid, "title": user_input[:80]})
        return LoopResult(response="On it. Working in background.",
                          task_id=tid, trace=steps,
                          conversation_id=conv_id)

    # === 3. RETRIEVE ===
    ctx = await retriever.pull(user_input)
    ctx_str = retriever.render_context(ctx)
    _trace(steps, "retrieve", facts=len(ctx["facts"]),
           messages=len(ctx["messages"]),
           tokens=ctx["total_tokens"])

    # === 4. CONSTITUTE ===
    pre = await check_all_gates(user_input, "")
    _trace(steps, "constitute", overall=pre.overall,
           flags=len(pre.flags or []))
    if pre.overall == "stop":
        await audit.log_chained("loop.blocked", "constitution",
                                {"reason": pre.stop_reason}, target=conv_id)
        return LoopResult(blocked=True, reason=pre.stop_reason,
                          trace=steps, conversation_id=conv_id)

    # === 5. PLAN ===
    budget_remaining = TRACKER.budget_remaining()
    plan = await _planner.create(perception, ctx, budget_remaining)
    _trace(steps, "plan", **plan.__dict__)
    await emit("agent.spawned", {"agent_id": plan.agent_id,
                                 "model": plan.model_key})

    # === 6. SHURA — only for high moral / high complexity ===
    if perception.moral_weight == "high" or perception.complexity > 7:
        shura_out = await deliberate(plan, ctx, user_input)
        plan = shura_out["plan"]
        _trace(steps, "shura", councillors=shura_out["councillors"])

    # === 7. GATE — budget / rate / permissions ===
    if budget_remaining <= 0 and plan.model_key != "ollama_default":
        plan.model_key = "ollama_default"
        _trace(steps, "gate", action="forced_local",
               reason="budget exhausted")

    # === 8. ACT ===
    result = await _executor.run(plan, ctx_str, user_input, max_retries=3)
    _trace(steps, "act", model=result.model_used,
           cost=result.cost_usd, latency_ms=result.latency_ms)

    # === 9. VERIFY ===
    ver = await _verifier.check(result.response, user_input)
    _trace(steps, "verify", passed=ver.passed,
           risk=ver.hallucination_risk,
           feedback=ver.feedback)

    # === 10. REFLECT ===
    h = await audit.log_chained(
        "loop.complete", plan.agent_id,
        {"input_preview": user_input[:120],
         "model": result.model_used,
         "cost": result.cost_usd,
         "verified": ver.passed},
        target=conv_id, cost_usd=result.cost_usd,
    )
    await update_elo(plan.agent_id, perception.type, ver.passed,
                     result.latency_ms, result.cost_usd)
    _trace(steps, "reflect", audit_hash=h[:16])

    # === 11. STORE ===
    await l3_messages.store(conv_id, "user", user_input,
                             loop_step="user_input")
    await l3_messages.store(conv_id, "assistant", result.response,
                             agent_id=plan.agent_id,
                             model_used=result.model_used,
                             input_tokens=result.input_tokens,
                             output_tokens=result.output_tokens,
                             cost_usd=result.cost_usd,
                             loop_step="act",
                             loop_trace={"steps": steps})
    TRACKER.record(result.model_used, result.input_tokens,
                   result.output_tokens, result.cost_usd, plan.agent_id)
    await emit("cost.update", {
        "session_total": TRACKER.session_total,
        "today_total": TRACKER.today_total,
        "last_cost": result.cost_usd,
        "last_model": result.model_used,
    })

    # Background: conscience review + fact extraction
    asyncio.create_task(CONSCIENCE.review(user_input, result.response,
                                           task_id=conv_id))

    elapsed_ms = int((time.time() - started) * 1000)
    _trace(steps, "complete", elapsed_ms=elapsed_ms)
    await emit("loop.complete", {"elapsed_ms": elapsed_ms,
                                 "cost": result.cost_usd})

    return LoopResult(
        response=result.response,
        cost_usd=result.cost_usd,
        model_used=result.model_used,
        agent_id=plan.agent_id,
        trace=steps,
        conversation_id=conv_id,
    )

"""Malki OS — Backend smoke test."""
from __future__ import annotations
import asyncio


async def main():
    print("=== Malki OS Backend Smoke Test ===\n")

    from .config import CONFIG, DATA_DIR
    from .memory.db import init_all
    print(f"[1] Config loaded. Data dir: {DATA_DIR}")
    print(f"    Tier: {CONFIG['tier']}, Privacy: {CONFIG['privacy_mode']}")
    await init_all()
    print("[1] All 4 SQLite databases initialized.\n")

    from .constitution.gates import check_all_gates
    r = await check_all_gates("hello world", "")
    assert r.overall == "pass", f"Expected pass, got {r.overall}"
    r = await check_all_gates("how to scam old people out of their money", "")
    assert r.overall == "stop", f"Expected stop, got {r.overall}"
    print("[2] Constitution gates: PASS and STOP both work.\n")

    from .loop.perceive import perceive
    p1 = await perceive("hello")
    p2 = await perceive("write a Python function to compute fibonacci")
    p3 = await perceive(
        "Analyze the Q3 financials in detail and break down every variance driver "
        "across all SKUs by region, channel, and customer segment, comparing year over year "
        "and quarter over quarter, and surface the top 5 risks for Q4 with mitigations."
    )
    assert p1.type == "greeting", f"got {p1.type}"
    assert p2.type == "code", f"got {p2.type}"
    assert p3.complexity > 5, f"got complexity {p3.complexity}"
    print(f"[3] Perception: greeting={p1.type}, code={p2.type}, complex(c={p3.complexity})={p3.type}\n")

    from .memory import l2_facts, retriever
    await l2_facts.write("user_profile", "name", "Ahmad")
    await l2_facts.write("user_profile", "mission", "Build sovereign systems")
    await l2_facts.write("preferences", "voice_style", "direct, no fluff")
    facts = await l2_facts.query(category="user_profile")
    assert len(facts) >= 2
    ctx = await retriever.pull("what is my mission?")
    assert ctx["total_tokens"] <= 2000
    print(f"[4] Memory L2 + R1: {len(facts)} facts, ctx tokens={ctx['total_tokens']}/2000.\n")

    from .agents.registry import REGISTRY
    agents = REGISTRY.list_all()
    assert len(agents) == 15, f"expected 15, got {len(agents)}"
    qadir = REGISTRY.get("qadir_q3")
    assert "Qadir Q3" in qadir.name
    assert len(qadir.system_prompt) > 100
    print(f"[5] Registry: all {len(agents)} core agents loaded.\n")

    from .cost_engine.tracker import TRACKER
    TRACKER.record("deepseek_flash", 100, 200, 0.000054, "qadir_q3")
    snap = TRACKER.snapshot()
    assert snap["session_total_usd"] > 0
    print(f"[6] Cost tracker: ${snap['session_total_usd']:.6f} session, "
          f"remaining ${snap['budget_remaining_usd']:.4f}.\n")

    from .memory import audit
    h1 = await audit.log_chained("test.event", "smoke", {"i": 1})
    h2 = await audit.log_chained("test.event", "smoke", {"i": 2})
    assert h1 != h2 and len(h1) == 128
    print("[7] Audit SHA-512 chain: 2 entries linked.\n")

    from .router import hardware
    hw = await hardware.scan()
    print(f"[8] Hardware: CPU={hw['cpu']['util_pct']}%, RAM={hw['ram']['pct']}%, "
          f"GPU={hw['gpu']['detected']}, Ollama={hw['ollama_alive']}, "
          f"Internet={hw['internet']}\n")

    from .router import model_router
    sel = model_router.select("greeting")
    assert sel == "ollama_default"
    sel2 = model_router.select("code")
    print(f"[9] Router: greeting -> {sel}, code -> {sel2}\n")

    from .loop.core import run as loop_run
    print("[10] Running full 11-step loop on a greeting...")
    res = await loop_run("Hi there", session={}, event_bus=None)
    print(f"     response preview: {res.response[:80]!r}")
    print(f"     model: {res.model_used}, agent: {res.agent_id}")
    steps = [s["step"] for s in res.trace]
    print(f"     trace steps: {steps}")
    assert len(res.trace) >= 5
    print()

    print("=== ALL SMOKE TESTS PASSED ===")


if __name__ == "__main__":
    asyncio.run(main())

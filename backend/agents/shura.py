"""
Shura council — deliberation for high-impact decisions.
Lightweight: 3 advisor perspectives → consensus plan.
"""
from __future__ import annotations
from typing import Dict, List


COUNCILLORS: List[str] = ["empire_builder", "researcher", "conscience"]


async def deliberate(plan, ctx, user_input: str) -> Dict:
    """
    Lightweight Shura — picks councillors, returns refined plan.
    For now: append shura_advice to plan.subtasks.
    """
    advice = []
    for c in COUNCILLORS:
        if c == "empire_builder":
            advice.append("Verify revenue lever before committing budget.")
        elif c == "researcher":
            advice.append("Cross-reference at least 2 sources for any factual claim.")
        elif c == "conscience":
            advice.append("Re-check constitution before output.")

    # mutate plan to include the deliberation outcome
    plan.subtasks = plan.subtasks + advice
    return {"plan": plan, "councillors": COUNCILLORS, "advice": advice}

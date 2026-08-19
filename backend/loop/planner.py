"""Step 5: PLAN — pick hemisphere + agent + model."""
from __future__ import annotations
from dataclasses import dataclass
from typing import List
from ..router import model_router
from ..config import CONFIG


HEMISPHERE_MAP = {
    "code":     "left",
    "analysis": "left",
    "planning": "prefrontal",
    "creative": "right",
    "client":   "executive",
    "command":  "cerebellum",
    "question": "left",
    "greeting": "executive",
}

AGENT_MAP = {
    "greeting":  "qadir_q3",
    "question":  "qadir_q3",
    "command":   "file_manager",
    "code":      "coder",
    "creative":  "writer",
    "analysis":  "analyst",
    "planning":  "planner",
    "client":    "qadir_q3",
}


@dataclass
class Plan:
    agent_id: str
    hemisphere: str
    model_key: str
    subtasks: List[str]
    estimated_cost: float = 0.0


async def create(perception, context, budget_remaining: float = 1.0) -> Plan:
    privacy = CONFIG.get("privacy_mode", False)
    model_key = model_router.select(perception.type, privacy_mode=privacy,
                                     budget_remaining=budget_remaining)
    subtasks: List[str] = []
    if perception.complexity > 6:
        subtasks = ["understand", "draft", "verify", "polish"]
    elif perception.complexity > 3:
        subtasks = ["draft", "verify"]
    else:
        subtasks = ["respond"]
    return Plan(
        agent_id=AGENT_MAP.get(perception.type, "qadir_q3"),
        hemisphere=HEMISPHERE_MAP.get(perception.type, "executive"),
        model_key=model_key,
        subtasks=subtasks,
        estimated_cost=0.001 * perception.complexity,
    )

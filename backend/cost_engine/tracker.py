"""Cost tracker — session + day rollup."""
from __future__ import annotations
import time
from collections import defaultdict
from datetime import datetime
from typing import Dict, List
from ..config import CONFIG


class CostTracker:
    def __init__(self):
        self.session_total: float = 0.0
        self.today_total: float = 0.0
        self.today_date = datetime.now().date().isoformat()
        self.by_model: Dict[str, float] = defaultdict(float)
        self.by_agent: Dict[str, float] = defaultdict(float)
        self.history: List[dict] = []

    def _roll_today(self):
        today = datetime.now().date().isoformat()
        if today != self.today_date:
            self.today_date = today
            self.today_total = 0.0
            self.by_model.clear()
            self.by_agent.clear()

    def record(self, model: str, in_tok: int, out_tok: int,
               cost: float, agent_id: str = ""):
        self._roll_today()
        self.session_total += cost
        self.today_total += cost
        self.by_model[model] += cost
        if agent_id:
            self.by_agent[agent_id] += cost
        self.history.append({
            "ts": int(time.time() * 1000),
            "model": model, "agent": agent_id,
            "in": in_tok, "out": out_tok, "cost": cost,
        })
        self.history = self.history[-500:]

    def budget_remaining(self) -> float:
        budget = CONFIG.get("daily_budget_usd", 5.0)
        return max(0.0, budget - self.today_total)

    def soft_limit_breached(self) -> bool:
        budget = CONFIG.get("daily_budget_usd", 5.0)
        return self.today_total >= budget * CONFIG.get("soft_limit_pct", 0.80)

    def hard_limit_breached(self) -> bool:
        budget = CONFIG.get("daily_budget_usd", 5.0)
        return self.today_total >= budget * CONFIG.get("hard_limit_pct", 1.0)

    def snapshot(self) -> dict:
        return {
            "session_total_usd": round(self.session_total, 5),
            "today_total_usd": round(self.today_total, 5),
            "budget_remaining_usd": round(self.budget_remaining(), 5),
            "by_model": {k: round(v, 5) for k, v in self.by_model.items()},
            "by_agent": {k: round(v, 5) for k, v in self.by_agent.items()},
            "soft_limit_breached": self.soft_limit_breached(),
            "hard_limit_breached": self.hard_limit_breached(),
        }


TRACKER = CostTracker()

"""
Model router — task-type → model_key, with circuit breaker + fallback chain.
"""
from __future__ import annotations
import time
from typing import Dict, List
from ..config import CONFIG

ROUTING: Dict[str, str] = {
    "greeting":  "ollama_default",
    "question":  "deepseek_flash",
    "command":   "ollama_default",
    "code":      "deepseek_flash",
    "creative":  "gemini_flash",
    "analysis":  "deepseek_reasoner",
    "planning":  "deepseek_reasoner",
    "client":    "claude_sonnet",
}

FALLBACK_CHAIN: List[str] = [
    "ollama_default",
    "deepseek_flash",
    "gemini_flash",
    "claude_sonnet",
]


class CircuitBreaker:
    """3 failures opens; 60s cool-down; half-open retry."""
    def __init__(self, threshold: int = 3, cooldown: int = 60):
        self.threshold = threshold
        self.cooldown = cooldown
        self.fails: Dict[str, int] = {}
        self.opened_at: Dict[str, float] = {}

    def record_failure(self, model_key: str):
        self.fails[model_key] = self.fails.get(model_key, 0) + 1
        if self.fails[model_key] >= self.threshold:
            self.opened_at[model_key] = time.time()

    def record_success(self, model_key: str):
        self.fails.pop(model_key, None)
        self.opened_at.pop(model_key, None)

    def is_open(self, model_key: str) -> bool:
        if model_key not in self.opened_at:
            return False
        if time.time() - self.opened_at[model_key] > self.cooldown:
            # half-open: allow one retry
            self.fails[model_key] = self.threshold - 1
            self.opened_at.pop(model_key, None)
            return False
        return True


BREAKER = CircuitBreaker()


def select(task_type: str, privacy_mode: bool = False,
           budget_remaining: float = 1.0) -> str:
    """Pick a model_key for a given task type."""
    if privacy_mode or CONFIG.get("privacy_mode"):
        return "ollama_default"
    if budget_remaining <= 0:
        return "ollama_default"

    desired = ROUTING.get(task_type, "deepseek_flash")
    if BREAKER.is_open(desired):
        for fb in FALLBACK_CHAIN:
            if not BREAKER.is_open(fb):
                return fb
        return "ollama_default"

    # If GPU+vllm available, prefer it for code/analysis
    if CONFIG["models"]["vllm"]["enabled"] and task_type in ("code", "analysis"):
        return "vllm_local"

    # Validate provider availability
    prov = desired.split("_")[0]
    if prov in CONFIG["models"] and not CONFIG["models"][prov].get("enabled"):
        return "ollama_default"
    return desired


def fallback_chain(failed: str) -> List[str]:
    """Return fallback list excluding the failed key."""
    return [k for k in FALLBACK_CHAIN if k != failed]

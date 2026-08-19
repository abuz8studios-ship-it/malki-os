"""Step 8: ACT — execute plan, stream tokens, retry on failure."""
from __future__ import annotations
import asyncio
from dataclasses import dataclass
from typing import AsyncIterator, List, Optional

from ..router import llm_client, model_router
from ..agents.registry import REGISTRY


@dataclass
class ExecResult:
    response: str
    model_used: str
    cost_usd: float
    input_tokens: int
    output_tokens: int
    latency_ms: int
    error: Optional[str] = None


def build_messages(plan, context_str: str, user_input: str) -> List[dict]:
    sys_prompt = REGISTRY.get_prompt(plan.agent_id)
    return [
        {"role": "system", "content": sys_prompt},
        {"role": "system", "content": f"CONTEXT (max 2000 tokens):\n{context_str}"},
        {"role": "user", "content": user_input},
    ]


async def run(plan, context_str: str, user_input: str,
              max_retries: int = 3) -> ExecResult:
    """Non-streaming run with retry + fallback chain."""
    msgs = build_messages(plan, context_str, user_input)
    tried = []
    candidates = [plan.model_key] + model_router.fallback_chain(plan.model_key)
    last_err = None
    for model_key in candidates[:max_retries + 1]:
        if model_key in tried:
            continue
        tried.append(model_key)
        resp = await llm_client.generate(model_key, msgs, max_tokens=1024)
        if resp.error or not resp.content.strip():
            model_router.BREAKER.record_failure(model_key)
            last_err = resp.error or "empty response"
            await asyncio.sleep(0.3)
            continue
        model_router.BREAKER.record_success(model_key)
        return ExecResult(
            response=resp.content,
            model_used=model_key,
            cost_usd=resp.cost_usd,
            input_tokens=resp.input_tokens,
            output_tokens=resp.output_tokens,
            latency_ms=resp.latency_ms,
        )
    return ExecResult(
        response=f"[All models failed: {last_err}]",
        model_used="none", cost_usd=0.0,
        input_tokens=0, output_tokens=0,
        latency_ms=0, error=last_err,
    )


async def stream(plan, context_str: str, user_input: str) -> AsyncIterator[str]:
    """Streaming variant — yields chunks for SSE."""
    msgs = build_messages(plan, context_str, user_input)
    async for chunk in llm_client.stream(plan.model_key, msgs, max_tokens=1024):
        yield chunk

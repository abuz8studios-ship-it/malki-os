"""
Unified OpenAI-compatible LLM client.
Single interface for: Ollama, vLLM, DeepSeek, Claude, Gemini, OpenAI, OpenRouter, ABUZ8 Managed.
Streaming via async iterator.
"""
from __future__ import annotations
import json
import time
from dataclasses import dataclass, field
from typing import AsyncIterator, List, Dict, Optional
import httpx

from ..config import CONFIG


@dataclass
class LLMResponse:
    content: str = ""
    model: str = ""
    provider: str = ""
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0
    latency_ms: int = 0
    finish_reason: str = "stop"
    error: Optional[str] = None


# Per-million token pricing (input, output) — USD
PRICING: Dict[str, tuple] = {
    "ollama_default":     (0.0, 0.0),
    "vllm_local":         (0.0, 0.0),
    "deepseek_flash":     (0.18, 0.18),
    "deepseek_reasoner":  (0.55, 0.55),
    "claude_sonnet":      (3.0, 15.0),
    "gemini_flash":       (0.10, 0.40),
    "openai_gpt4o":       (2.50, 10.0),
    "openrouter_default": (1.0, 1.0),
    "managed_claude":     (3.0, 15.0),
    "managed_deepseek":   (0.18, 0.18),
    "managed_gemini":     (0.10, 0.40),
    "managed_openai":     (2.50, 10.0),
}


PROVIDER_ENDPOINTS = {
    "ollama":     ("ollama",     None,                                                   None),
    "vllm":       ("openai",     None,                                                   None),
    "deepseek":   ("openai",     "https://api.deepseek.com/v1",                         "deepseek_flash"),
    "openai":     ("openai",     "https://api.openai.com/v1",                           "openai_gpt4o"),
    "openrouter": ("openai",     "https://openrouter.ai/api/v1",                        "openrouter_default"),
    "anthropic":  ("anthropic",  "https://api.anthropic.com/v1",                        "claude_sonnet"),
    "gemini":     ("gemini",     "https://generativelanguage.googleapis.com/v1beta",    "gemini_flash"),
    "managed":    ("openai",     None,                                                   None),
}


# Real provider model names per logical key
MODEL_NAMES = {
    "deepseek_flash":    "deepseek-chat",
    "deepseek_reasoner": "deepseek-reasoner",
    "claude_sonnet":     "claude-sonnet-4-6",
    "gemini_flash":      "gemini-2.0-flash",
    "openai_gpt4o":      "gpt-4o",
    "openrouter_default":"openrouter/auto",
    "managed_claude":    "claude-sonnet-4-6",
    "managed_deepseek":  "deepseek-chat",
    "managed_gemini":    "gemini-2.0-flash",
    "managed_openai":    "gpt-4o",
}


def cost_of(model_key: str, in_tok: int, out_tok: int) -> float:
    p = PRICING.get(model_key, (0.0, 0.0))
    return (in_tok * p[0] + out_tok * p[1]) / 1_000_000.0


async def _ollama_stream(model: str, messages: List[dict],
                         max_tokens: int) -> AsyncIterator[str]:
    host = CONFIG["models"]["ollama"]["host"]
    body = {"model": model, "messages": messages, "stream": True,
            "options": {"num_predict": max_tokens}}
    async with httpx.AsyncClient(timeout=120) as client:
        async with client.stream("POST", f"{host}/api/chat", json=body) as r:
            async for line in r.aiter_lines():
                if not line:
                    continue
                try:
                    chunk = json.loads(line)
                    msg = chunk.get("message", {}).get("content", "")
                    if msg:
                        yield msg
                    if chunk.get("done"):
                        break
                except Exception:
                    continue


async def _openai_compatible_stream(base: str, key: str, model: str,
                                    messages: List[dict],
                                    max_tokens: int) -> AsyncIterator[str]:
    headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}
    body = {"model": model, "messages": messages, "stream": True,
            "max_tokens": max_tokens}
    async with httpx.AsyncClient(timeout=120) as client:
        async with client.stream("POST", f"{base}/chat/completions",
                                  headers=headers, json=body) as r:
            async for line in r.aiter_lines():
                if not line or not line.startswith("data:"):
                    continue
                payload = line[5:].strip()
                if payload == "[DONE]":
                    break
                try:
                    chunk = json.loads(payload)
                    delta = chunk["choices"][0].get("delta", {}).get("content", "")
                    if delta:
                        yield delta
                except Exception:
                    continue


async def _anthropic_stream(key: str, model: str, messages: List[dict],
                            max_tokens: int) -> AsyncIterator[str]:
    headers = {
        "x-api-key": key,
        "anthropic-version": "2023-06-01",
        "content-type": "application/json",
    }
    sys = ""
    msgs = []
    for m in messages:
        if m["role"] == "system":
            sys += m["content"] + "\n"
        else:
            msgs.append(m)
    body = {"model": model, "max_tokens": max_tokens, "system": sys.strip(),
            "messages": msgs, "stream": True}
    async with httpx.AsyncClient(timeout=120) as client:
        async with client.stream("POST", "https://api.anthropic.com/v1/messages",
                                  headers=headers, json=body) as r:
            async for line in r.aiter_lines():
                if not line or not line.startswith("data:"):
                    continue
                payload = line[5:].strip()
                try:
                    chunk = json.loads(payload)
                    if chunk.get("type") == "content_block_delta":
                        d = chunk.get("delta", {}).get("text", "")
                        if d:
                            yield d
                except Exception:
                    continue


async def stream(model_key: str, messages: List[dict],
                 max_tokens: int = 1024) -> AsyncIterator[str]:
    """Yield content chunks for a given logical model key."""
    if model_key == "ollama_default":
        async for c in _ollama_stream(CONFIG["models"]["ollama"]["default"],
                                       messages, max_tokens):
            yield c
        return
    if model_key == "vllm_local":
        async for c in _openai_compatible_stream(
                CONFIG["models"]["vllm"]["host"] + "/v1", "EMPTY",
                CONFIG["models"]["vllm"].get("default", "default"),
                messages, max_tokens):
            yield c
        return

    # Find provider
    provider = None
    for prov in ("deepseek", "openai", "openrouter", "anthropic", "gemini", "managed"):
        if model_key.startswith(prov):
            provider = prov; break
    if model_key.startswith("claude"):
        provider = "anthropic"

    if not provider:
        yield f"[router] unknown model_key: {model_key}"
        return

    pcfg = CONFIG["models"][provider]
    if not pcfg.get("enabled"):
        yield f"[router] provider '{provider}' not enabled — falling back to ollama"
        async for c in _ollama_stream(CONFIG["models"]["ollama"]["default"],
                                       messages, max_tokens):
            yield c
        return

    real_model = MODEL_NAMES.get(model_key, model_key)
    kind, base, _ = PROVIDER_ENDPOINTS[provider]

    if provider == "managed":
        base = pcfg["base"] + "/openai"  # routes through ABUZ8 gateway
        key = pcfg["token"]
        async for c in _openai_compatible_stream(base, key, real_model,
                                                  messages, max_tokens):
            yield c
        return

    if kind == "openai":
        async for c in _openai_compatible_stream(base, pcfg["key"],
                                                  real_model, messages,
                                                  max_tokens):
            yield c
    elif kind == "anthropic":
        async for c in _anthropic_stream(pcfg["key"], real_model,
                                          messages, max_tokens):
            yield c
    elif kind == "gemini":
        # Gemini uses a different endpoint shape — convert to OpenAI-compat via openrouter or direct
        url = f"{base}/models/{real_model}:streamGenerateContent?key={pcfg['key']}"
        contents = [{"role": "user" if m["role"] != "assistant" else "model",
                     "parts": [{"text": m["content"]}]} for m in messages
                    if m["role"] != "system"]
        body = {"contents": contents,
                "generationConfig": {"maxOutputTokens": max_tokens}}
        async with httpx.AsyncClient(timeout=120) as client:
            async with client.stream("POST", url, json=body) as r:
                async for line in r.aiter_lines():
                    if not line:
                        continue
                    try:
                        # Gemini streams JSON arrays — naive parse
                        if line.strip().startswith("\"text\":"):
                            t = json.loads("{" + line.strip().rstrip(",") + "}")
                            yield t.get("text", "")
                    except Exception:
                        continue


async def generate(model_key: str, messages: List[dict],
                   max_tokens: int = 1024) -> LLMResponse:
    """Non-streaming wrapper — collects stream into a single response."""
    started = time.time()
    out = ""
    err = None
    try:
        async for chunk in stream(model_key, messages, max_tokens):
            out += chunk
    except Exception as e:
        err = str(e)
    latency = int((time.time() - started) * 1000)
    in_tok = sum(len(m.get("content", "")) for m in messages) // 4
    out_tok = max(1, len(out) // 4)
    return LLMResponse(
        content=out, model=model_key, provider=model_key.split("_")[0],
        input_tokens=in_tok, output_tokens=out_tok,
        cost_usd=cost_of(model_key, in_tok, out_tok),
        latency_ms=latency, error=err,
    )

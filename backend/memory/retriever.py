"""
R1 Retriever — pulls ONLY relevant context. Hard-capped at 2000 tokens.
Never loads full history. Never bloats inference.
"""
from __future__ import annotations
from typing import List, Dict, Any
from . import l2_facts, l3_messages

# rough token estimate: 1 token ≈ 4 chars
TOKEN_ESTIMATE = 4
MAX_CONTEXT_TOKENS = 2000


def _tokens(text: str) -> int:
    return max(1, len(text) // TOKEN_ESTIMATE)


async def pull(query: str,
               relevant_categories: List[str] = None,
               max_tokens: int = MAX_CONTEXT_TOKENS) -> Dict[str, Any]:
    """
    Returns {facts:[...], messages:[...], total_tokens:int}.
    Hard cap. Never exceeds.
    """
    relevant_categories = relevant_categories or [
        "user_profile", "preferences", "current_project", "active_goals"
    ]

    used = 0
    facts: List[Dict[str, Any]] = []

    # 1. Pull facts from relevant categories
    for cat in relevant_categories:
        if used >= max_tokens:
            break
        rows = await l2_facts.query(category=cat, limit=10)
        for r in rows:
            t = _tokens(f"{r['key']}: {r['value']}")
            if used + t > max_tokens:
                break
            facts.append(r); used += t

    # 2. Pull semantically-related messages via FTS5
    msgs: List[Dict[str, Any]] = []
    remaining = max_tokens - used
    if remaining > 100 and query.strip():
        rows = await l3_messages.search_fts5(query, limit=5)
        for r in rows:
            t = _tokens(r["content"])
            if used + t > max_tokens:
                break
            msgs.append(r); used += t

    return {"facts": facts, "messages": msgs, "total_tokens": used,
            "max_tokens": max_tokens}


def render_context(ctx: Dict[str, Any]) -> str:
    """Compact textual rendering for prompt injection."""
    parts: List[str] = []
    if ctx["facts"]:
        parts.append("=== KNOWN FACTS ===")
        for f in ctx["facts"]:
            parts.append(f"[{f['category']}] {f['key']}: {f['value']}")
    if ctx["messages"]:
        parts.append("\n=== RELEVANT PRIOR EXCHANGES ===")
        for m in ctx["messages"]:
            parts.append(f"[{m['role']}] {m['content'][:200]}")
    return "\n".join(parts)

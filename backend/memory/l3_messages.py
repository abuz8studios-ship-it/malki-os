"""L3 — Permanent message store with FTS5 search."""
from __future__ import annotations
import json
import uuid
from typing import Optional, List, Dict, Any
from .db import conn, MESSAGES_DB


async def store(conversation_id: str, role: str, content: str,
                agent_id: Optional[str] = None,
                task_id: Optional[str] = None,
                model_used: Optional[str] = None,
                input_tokens: int = 0, output_tokens: int = 0,
                cost_usd: float = 0.0,
                loop_step: Optional[str] = None,
                loop_trace: Optional[dict] = None) -> int:
    async with conn(MESSAGES_DB) as db:
        cur = await db.execute(
            """INSERT INTO messages_raw
               (conversation_id, role, content, agent_id, task_id, model_used,
                input_tokens, output_tokens, cost_usd, loop_step, loop_trace_json)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (conversation_id, role, content, agent_id, task_id, model_used,
             input_tokens, output_tokens, cost_usd, loop_step,
             json.dumps(loop_trace) if loop_trace else None)
        )
        # ensure conversation row
        await db.execute(
            """INSERT INTO conversations(id, title, message_count, total_cost)
               VALUES (?, ?, 1, ?)
               ON CONFLICT(id) DO UPDATE SET
                   message_count = message_count + 1,
                   total_cost = total_cost + ?,
                   updated_at = datetime('now')""",
            (conversation_id, content[:60], cost_usd, cost_usd)
        )
        await db.commit()
        return cur.lastrowid or 0


async def get_conversation(conversation_id: str, limit: int = 100) -> List[Dict[str, Any]]:
    async with conn(MESSAGES_DB) as db:
        db.row_factory = lambda c, r: {d[0]: r[i] for i, d in enumerate(c.description)}
        cur = await db.execute(
            """SELECT id, role, content, agent_id, model_used,
                      input_tokens, output_tokens, cost_usd, loop_step, created_at
                 FROM messages_raw
                WHERE conversation_id = ?
                ORDER BY id ASC LIMIT ?""",
            (conversation_id, limit)
        )
        return list(await cur.fetchall())


async def search_fts5(query: str, limit: int = 10) -> List[Dict[str, Any]]:
    """FTS5 search across all messages — relevance ranked."""
    if not query.strip():
        return []
    # FTS5 needs the query token-safe — basic sanitize
    safe = query.replace('"', ' ').strip()
    async with conn(MESSAGES_DB) as db:
        db.row_factory = lambda c, r: {d[0]: r[i] for i, d in enumerate(c.description)}
        try:
            cur = await db.execute(
                """SELECT m.id, m.conversation_id, m.role, m.content,
                          m.agent_id, m.created_at,
                          bm25(messages_fts) AS rank
                     FROM messages_fts f
                     JOIN messages_raw m ON m.id = f.rowid
                    WHERE messages_fts MATCH ?
                    ORDER BY rank LIMIT ?""",
                (safe, limit)
            )
            return list(await cur.fetchall())
        except Exception:
            return []


def new_conversation_id() -> str:
    return f"conv_{uuid.uuid4().hex[:16]}"

"""SHA-512 chained audit log. Tamper-evident."""
from __future__ import annotations
import hashlib
import json
from typing import Optional
from .db import conn, AUDIT_DB


async def _last_hash() -> Optional[str]:
    async with conn(AUDIT_DB) as db:
        cur = await db.execute(
            "SELECT payload_hash FROM audit_log ORDER BY id DESC LIMIT 1"
        )
        row = await cur.fetchone()
        return row[0] if row else None


async def log_chained(action: str, actor: str, payload: dict,
                      target: str = "", cost_usd: float = 0.0) -> str:
    prev = await _last_hash() or "0" * 128
    payload_str = json.dumps(payload, sort_keys=True, default=str)
    h = hashlib.sha512((prev + action + actor + payload_str).encode()).hexdigest()
    async with conn(AUDIT_DB) as db:
        await db.execute(
            """INSERT INTO audit_log
               (action, actor, target, payload_hash, prev_hash, payload_json, cost_usd)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (action, actor, target, h, prev, payload_str, cost_usd)
        )
        await db.commit()
    return h


async def query(limit: int = 100):
    async with conn(AUDIT_DB) as db:
        db.row_factory = lambda c, r: {d[0]: r[i] for i, d in enumerate(c.description)}
        cur = await db.execute(
            "SELECT id, action, actor, target, cost_usd, created_at "
            "FROM audit_log ORDER BY id DESC LIMIT ?", (limit,)
        )
        return list(await cur.fetchall())

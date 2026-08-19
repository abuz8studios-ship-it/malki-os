"""L2 — Permanent facts. Categorized, key-value, indexed."""
from __future__ import annotations
from typing import Optional, List, Dict, Any
from .db import conn, MEMORY_DB


async def write(category: str, key: str, value: str,
                confidence: float = 1.0, source: str = "user") -> int:
    async with conn(MEMORY_DB) as db:
        cur = await db.execute(
            """INSERT INTO facts(category, key, value, confidence, source)
               VALUES (?, ?, ?, ?, ?)
               ON CONFLICT(category, key) DO UPDATE SET
                   value=excluded.value,
                   confidence=excluded.confidence,
                   source=excluded.source,
                   updated_at=datetime('now')""",
            (category, key, value, confidence, source)
        )
        await db.commit()
        return cur.lastrowid or 0


async def query(category: Optional[str] = None,
                key: Optional[str] = None,
                q: Optional[str] = None,
                limit: int = 50) -> List[Dict[str, Any]]:
    sql = "SELECT id, category, key, value, confidence, source, created_at FROM facts WHERE 1=1"
    args: list = []
    if category:
        sql += " AND category = ?"; args.append(category)
    if key:
        sql += " AND key = ?"; args.append(key)
    if q:
        sql += " AND (value LIKE ? OR key LIKE ?)"
        args.extend([f"%{q}%", f"%{q}%"])
    sql += " ORDER BY updated_at DESC LIMIT ?"
    args.append(limit)
    async with conn(MEMORY_DB) as db:
        db.row_factory = lambda c, r: {d[0]: r[i] for i, d in enumerate(c.description)}
        cur = await db.execute(sql, args)
        rows = await cur.fetchall()
        # bump access counts
        if rows:
            ids = [r["id"] for r in rows]
            await db.execute(
                f"UPDATE facts SET access_count = access_count + 1 "
                f"WHERE id IN ({','.join('?' * len(ids))})", ids
            )
            await db.commit()
        return list(rows)


async def delete(fact_id: int) -> bool:
    async with conn(MEMORY_DB) as db:
        cur = await db.execute("DELETE FROM facts WHERE id = ?", (fact_id,))
        await db.commit()
        return cur.rowcount > 0

"""ELO scoring for agents per task type. RLM signal."""
from __future__ import annotations
from ..memory.db import conn, MEMORY_DB

K = 24.0
DEFAULT_ELO = 1500.0


async def update_elo(agent_id: str, task_type: str, success: bool,
                     latency_ms: int = 0, cost_usd: float = 0.0):
    expected = 0.5  # baseline; future: compare against alternatives
    actual = 1.0 if success else 0.0
    async with conn(MEMORY_DB) as db:
        cur = await db.execute(
            "SELECT elo_score, total_tasks, successes, failures, "
            "       avg_latency_ms, avg_cost_usd "
            "FROM agent_scores WHERE agent_id=? AND task_type=?",
            (agent_id, task_type)
        )
        row = await cur.fetchone()
        if row:
            elo, n, s, f, alat, acost = row
        else:
            elo, n, s, f, alat, acost = DEFAULT_ELO, 0, 0, 0, 0.0, 0.0
        new_elo = elo + K * (actual - expected)
        n += 1
        if success: s += 1
        else: f += 1
        new_alat = (alat * (n - 1) + latency_ms) / n
        new_acost = (acost * (n - 1) + cost_usd) / n
        await db.execute(
            """INSERT INTO agent_scores
               (agent_id, task_type, elo_score, total_tasks, successes,
                failures, success_rate, avg_latency_ms, avg_cost_usd)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
               ON CONFLICT(agent_id, task_type) DO UPDATE SET
                   elo_score=excluded.elo_score,
                   total_tasks=excluded.total_tasks,
                   successes=excluded.successes,
                   failures=excluded.failures,
                   success_rate=excluded.success_rate,
                   avg_latency_ms=excluded.avg_latency_ms,
                   avg_cost_usd=excluded.avg_cost_usd""",
            (agent_id, task_type, new_elo, n, s, f, s / n if n else 0,
             new_alat, new_acost)
        )
        await db.commit()


async def get_scores(agent_id: str = None):
    sql = "SELECT * FROM agent_scores"
    args = []
    if agent_id:
        sql += " WHERE agent_id = ?"; args.append(agent_id)
    async with conn(MEMORY_DB) as db:
        db.row_factory = lambda c, r: {d[0]: r[i] for i, d in enumerate(c.description)}
        cur = await db.execute(sql, args)
        return list(await cur.fetchall())

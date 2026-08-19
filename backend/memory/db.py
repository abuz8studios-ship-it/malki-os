"""
Malki OS — Database initializers.
4 SQLite databases — exact schemas from spec.
- session.db    : current session + onboarding
- memory.db     : facts, ELO, entities (WAL mode)
- messages.db   : conversations + FTS5 (DEFAULT journal — WAL corrupts FTS5)
- audit.db      : SHA-512 chained audit log + conscience log
"""
from __future__ import annotations
import aiosqlite
from pathlib import Path
from ..config import DATA_DIR

SESSION_DB  = DATA_DIR / "session.db"
MEMORY_DB   = DATA_DIR / "memory.db"
MESSAGES_DB = DATA_DIR / "messages.db"
AUDIT_DB    = DATA_DIR / "audit.db"


SESSION_SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions (
    id TEXT PRIMARY KEY DEFAULT (lower(hex(randomblob(16)))),
    user_name TEXT NOT NULL,
    user_mission TEXT,
    created_at TEXT DEFAULT (datetime('now')),
    last_active TEXT DEFAULT (datetime('now')),
    state_json TEXT DEFAULT '{}',
    panel_layout TEXT DEFAULT '{}',
    active_persona TEXT DEFAULT 'qadir_q3',
    active_conversation_id TEXT,
    preferences_json TEXT DEFAULT '{}'
);

CREATE TABLE IF NOT EXISTS onboarding (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL REFERENCES sessions(id),
    user_name TEXT NOT NULL,
    mission TEXT,
    goals TEXT,
    permissions TEXT DEFAULT '{}',
    api_keys TEXT DEFAULT '{}',
    privacy_mode INTEGER DEFAULT 0,
    completed_at TEXT DEFAULT (datetime('now'))
);
"""

MEMORY_SCHEMA = """
PRAGMA journal_mode=WAL;

CREATE TABLE IF NOT EXISTS facts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    category TEXT NOT NULL,
    key TEXT NOT NULL,
    value TEXT NOT NULL,
    confidence REAL DEFAULT 1.0,
    source TEXT,
    access_count INTEGER DEFAULT 0,
    created_at TEXT DEFAULT (datetime('now')),
    updated_at TEXT DEFAULT (datetime('now')),
    UNIQUE(category, key)
);
CREATE INDEX IF NOT EXISTS idx_facts_cat ON facts(category);

CREATE TABLE IF NOT EXISTS agent_scores (
    agent_id TEXT NOT NULL,
    task_type TEXT NOT NULL,
    elo_score REAL DEFAULT 1500.0,
    total_tasks INTEGER DEFAULT 0,
    successes INTEGER DEFAULT 0,
    failures INTEGER DEFAULT 0,
    success_rate REAL DEFAULT 0.0,
    avg_latency_ms REAL DEFAULT 0.0,
    avg_cost_usd REAL DEFAULT 0.0,
    PRIMARY KEY(agent_id, task_type)
);

CREATE TABLE IF NOT EXISTS task_outcomes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id TEXT NOT NULL,
    agent_id TEXT NOT NULL,
    task_type TEXT NOT NULL,
    model_used TEXT,
    success INTEGER NOT NULL,
    user_rating INTEGER,
    latency_ms INTEGER,
    cost_usd REAL,
    created_at TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS entities (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    entity_type TEXT NOT NULL,
    properties TEXT DEFAULT '{}',
    embedding BLOB,
    created_at TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS entity_relations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_id INTEGER REFERENCES entities(id),
    target_id INTEGER REFERENCES entities(id),
    relation TEXT NOT NULL,
    weight REAL DEFAULT 1.0,
    created_at TEXT DEFAULT (datetime('now'))
);
"""

# IMPORTANT: messages.db stays on DEFAULT journal — FTS5 corrupts under WAL.
MESSAGES_SCHEMA = """
CREATE TABLE IF NOT EXISTS messages_raw (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    conversation_id TEXT NOT NULL,
    role TEXT NOT NULL,
    content TEXT NOT NULL,
    agent_id TEXT,
    task_id TEXT,
    model_used TEXT,
    input_tokens INTEGER DEFAULT 0,
    output_tokens INTEGER DEFAULT 0,
    cost_usd REAL DEFAULT 0.0,
    loop_step TEXT,
    loop_trace_json TEXT,
    created_at TEXT DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_msg_conv ON messages_raw(conversation_id);
CREATE INDEX IF NOT EXISTS idx_msg_time ON messages_raw(created_at);

CREATE VIRTUAL TABLE IF NOT EXISTS messages_fts USING fts5(
    content, role, agent_id,
    content='messages_raw', content_rowid='id',
    tokenize='porter unicode61'
);

CREATE TRIGGER IF NOT EXISTS messages_ai AFTER INSERT ON messages_raw BEGIN
    INSERT INTO messages_fts(rowid, content, role, agent_id)
    VALUES (new.id, new.content, new.role, new.agent_id);
END;

CREATE TABLE IF NOT EXISTS conversations (
    id TEXT PRIMARY KEY,
    title TEXT,
    summary TEXT,
    message_count INTEGER DEFAULT 0,
    total_cost REAL DEFAULT 0.0,
    created_at TEXT DEFAULT (datetime('now')),
    updated_at TEXT DEFAULT (datetime('now'))
);
"""

AUDIT_SCHEMA = """
CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    action TEXT NOT NULL,
    actor TEXT NOT NULL,
    target TEXT,
    payload_hash TEXT NOT NULL,
    prev_hash TEXT,
    payload_json TEXT,
    cost_usd REAL DEFAULT 0.0,
    created_at TEXT DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_audit_time ON audit_log(created_at);

CREATE TABLE IF NOT EXISTS conscience_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    gate TEXT NOT NULL,
    level TEXT NOT NULL,
    reason TEXT,
    input_hash TEXT,
    output_hash TEXT,
    task_id TEXT,
    created_at TEXT DEFAULT (datetime('now'))
);
"""


async def init_all() -> None:
    """Create all 4 DBs + schemas. Idempotent."""
    for path, schema in [
        (SESSION_DB, SESSION_SCHEMA),
        (MEMORY_DB, MEMORY_SCHEMA),
        (MESSAGES_DB, MESSAGES_SCHEMA),
        (AUDIT_DB, AUDIT_SCHEMA),
    ]:
        async with aiosqlite.connect(path) as db:
            await db.executescript(schema)
            await db.commit()


def conn(path: Path):
    """Get an aiosqlite connection — caller manages lifecycle."""
    return aiosqlite.connect(path)

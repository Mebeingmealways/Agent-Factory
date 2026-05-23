import sqlite3
import json
from datetime import datetime
from pathlib import Path

DB_PATH = Path(__file__).parent.parent / "memory.db"


def _conn() -> sqlite3.Connection:
    c = sqlite3.connect(DB_PATH)
    c.execute("""
        CREATE TABLE IF NOT EXISTS sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT,
            agent TEXT,
            role TEXT,
            content TEXT,
            timestamp TEXT
        )
    """)
    c.commit()
    return c


def save(session_id: str, agent: str, role: str, content: str) -> None:
    with _conn() as c:
        c.execute(
            "INSERT INTO sessions (session_id, agent, role, content, timestamp) VALUES (?,?,?,?,?)",
            (session_id, agent, role, content, datetime.utcnow().isoformat()),
        )


def load(session_id: str, agent: str | None = None) -> list[dict]:
    with _conn() as c:
        if agent:
            rows = c.execute(
                "SELECT agent, role, content, timestamp FROM sessions WHERE session_id=? AND agent=? ORDER BY id",
                (session_id, agent),
            ).fetchall()
        else:
            rows = c.execute(
                "SELECT agent, role, content, timestamp FROM sessions WHERE session_id=? ORDER BY id",
                (session_id,),
            ).fetchall()
    return [{"agent": r[0], "role": r[1], "content": r[2], "timestamp": r[3]} for r in rows]


def save_artifact(session_id: str, key: str, value: dict) -> None:
    save(session_id, "__artifact__", key, json.dumps(value))


def load_artifact(session_id: str, key: str) -> dict | None:
    with _conn() as c:
        row = c.execute(
            "SELECT content FROM sessions WHERE session_id=? AND agent='__artifact__' AND role=? ORDER BY id DESC LIMIT 1",
            (session_id, key),
        ).fetchone()
    return json.loads(row[0]) if row else None

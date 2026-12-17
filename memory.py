"""SQLite-память Джарвиса: история диалога и факты о пользователе.

Без внешних зависимостей — только стандартный sqlite3.
"""
import sqlite3
import sys
import time
from contextlib import closing
from pathlib import Path

if getattr(sys, "frozen", False):
    _BASE_DIR = Path(sys.executable).resolve().parent
else:
    _BASE_DIR = Path(__file__).resolve().parent

DB_PATH = _BASE_DIR / "jarvis_memory.db"

_ROLES = ("user", "assistant")


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH), timeout=5)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    """Создать таблицы history и facts, если их ещё нет."""
    with closing(_connect()) as conn, conn:
        conn.execute(
            "CREATE TABLE IF NOT EXISTS history ("
            " id INTEGER PRIMARY KEY AUTOINCREMENT,"
            " role TEXT NOT NULL,"
            " content TEXT NOT NULL,"
            " ts REAL NOT NULL)"
        )
        conn.execute(
            "CREATE TABLE IF NOT EXISTS facts ("
            " id INTEGER PRIMARY KEY AUTOINCREMENT,"
            " fact TEXT UNIQUE NOT NULL,"
            " ts REAL NOT NULL)"
        )


def add_message(role: str, content: str) -> None:
    """Записать реплику диалога (role: "user" или "assistant")."""
    role = (role or "").strip().lower()
    content = (content or "").strip()
    if role not in _ROLES or not content:
        return
    with closing(_connect()) as conn, conn:
        conn.execute(
            "INSERT INTO history (role, content, ts) VALUES (?, ?, ?)",
            (role, content, time.time()),
        )


def get_recent_history(limit: int = 12) -> list:
    """Последние limit сообщений в хронологическом порядке."""
    try:
        limit = int(limit)
    except (TypeError, ValueError):
        limit = 12
    if limit <= 0:
        return []
    try:
        with closing(_connect()) as conn:
            rows = conn.execute(
                "SELECT role, content FROM history ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
    except sqlite3.Error:
        return []
    return [{"role": r["role"], "content": r["content"]} for r in reversed(rows)]


def add_fact(fact: str) -> bool:
    """Сохранить факт, дубликаты игнорируются. True — если факт новый."""
    fact = (fact or "").strip()
    if not fact:
        return False
    with closing(_connect()) as conn, conn:
        cur = conn.execute(
            "INSERT OR IGNORE INTO facts (fact, ts) VALUES (?, ?)",
            (fact, time.time()),
        )
        return cur.rowcount > 0


def get_all_facts() -> list:
    """Все сохранённые факты по порядку добавления."""
    try:
        with closing(_connect()) as conn:
            rows = conn.execute("SELECT fact FROM facts ORDER BY id").fetchall()
    except sqlite3.Error:
        return []
    return [r["fact"] for r in rows]


def clear_history() -> None:
    """Очистить историю диалога (факты не трогать)."""
    with closing(_connect()) as conn, conn:
        conn.execute("DELETE FROM history")

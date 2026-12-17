"""SQLite storage. Programs and workout sets are stored as JSON text: simple, enough for an MVP.

The database file comes from DATABASE_PATH (default: alani.db next to where the server runs).
"""
from __future__ import annotations

import json
import os
import sqlite3
from datetime import datetime, timezone
from typing import Optional

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    profile_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS programs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id),
    week_number INTEGER NOT NULL,
    created_at TEXT NOT NULL,
    program_json TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS workouts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id),
    program_id INTEGER NOT NULL REFERENCES programs(id),
    day_index INTEGER NOT NULL,
    date TEXT NOT NULL,
    sets_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def connect() -> sqlite3.Connection:
    # Read the env var on every call so tests can point to a temporary file.
    conn = sqlite3.connect(os.getenv("DATABASE_PATH", "alani.db"))
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with connect() as conn:
        conn.executescript(SCHEMA)


# ---------- users ----------

def create_user(profile: dict) -> int:
    with connect() as conn:
        cur = conn.execute(
            "INSERT INTO users (profile_json, created_at) VALUES (?, ?)",
            (json.dumps(profile), now_iso()),
        )
        return int(cur.lastrowid)


def get_user_profile(user_id: int) -> Optional[dict]:
    with connect() as conn:
        row = conn.execute("SELECT profile_json FROM users WHERE id = ?", (user_id,)).fetchone()
    return json.loads(row["profile_json"]) if row else None


# ---------- programs ----------

def save_program(user_id: int, week_number: int, program: dict) -> dict:
    """Insert a program and return it with id and created_at filled in."""
    created = now_iso()
    with connect() as conn:
        cur = conn.execute(
            "INSERT INTO programs (user_id, week_number, created_at, program_json) VALUES (?, ?, ?, ?)",
            (user_id, week_number, created, "{}"),
        )
        program_id = int(cur.lastrowid)
        program = {**program, "id": program_id, "user_id": user_id,
                   "week_number": week_number, "created_at": created}
        conn.execute("UPDATE programs SET program_json = ? WHERE id = ?",
                     (json.dumps(program), program_id))
    return program


def get_current_program(user_id: int) -> Optional[dict]:
    with connect() as conn:
        row = conn.execute(
            "SELECT program_json FROM programs WHERE user_id = ? ORDER BY id DESC LIMIT 1",
            (user_id,),
        ).fetchone()
    return json.loads(row["program_json"]) if row else None


def list_programs(user_id: int) -> list[dict]:
    """All stored programs of a user, oldest first (includes storage-only fields)."""
    with connect() as conn:
        rows = conn.execute(
            "SELECT program_json FROM programs WHERE user_id = ? ORDER BY week_number, id", (user_id,)
        ).fetchall()
    return [json.loads(r["program_json"]) for r in rows]


def get_program(program_id: int) -> Optional[dict]:
    with connect() as conn:
        row = conn.execute("SELECT program_json FROM programs WHERE id = ?", (program_id,)).fetchone()
    return json.loads(row["program_json"]) if row else None


# ---------- workouts (used by Alan's endpoints) ----------

def save_workout(log: dict) -> int:
    with connect() as conn:
        cur = conn.execute(
            "INSERT INTO workouts (user_id, program_id, day_index, date, sets_json, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (log["user_id"], log["program_id"], log["day_index"], log["date"],
             json.dumps(log["sets"]), now_iso()),
        )
        return int(cur.lastrowid)


def list_workouts(user_id: int) -> list[dict]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT * FROM workouts WHERE user_id = ? ORDER BY date DESC, id DESC", (user_id,)
        ).fetchall()
    return [
        {"id": r["id"], "user_id": r["user_id"], "program_id": r["program_id"],
         "day_index": r["day_index"], "date": r["date"], "sets": json.loads(r["sets_json"])}
        for r in rows
    ]

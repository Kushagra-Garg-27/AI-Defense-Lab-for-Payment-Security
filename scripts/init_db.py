"""
Aegis Loop — Idempotent database initialiser.

Creates data/aegis.db from scripts/schema.sql.
Safe to run multiple times — uses CREATE TABLE IF NOT EXISTS.

Usage:
    python scripts/init_db.py
"""

import pathlib
import sqlite3
import sys


def init_db() -> None:
    root = pathlib.Path(__file__).resolve().parent.parent
    schema_path = root / "scripts" / "schema.sql"
    db_path = root / "data" / "aegis.db"

    # Ensure the data/ directory exists
    db_path.parent.mkdir(parents=True, exist_ok=True)

    schema_sql = schema_path.read_text(encoding="utf-8")

    conn = sqlite3.connect(str(db_path), timeout=30.0)
    try:
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA busy_timeout = 30000;")
        conn.execute("PRAGMA synchronous = NORMAL;")
        conn.executescript(schema_sql)
        conn.commit()
    finally:
        conn.close()

    # Verify: count the tables created
    conn = sqlite3.connect(str(db_path))
    try:
        tables = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
        ).fetchall()
        print(f"[OK] Database ready at {db_path}")
        print(f"  Tables ({len(tables)}): {', '.join(t[0] for t in tables)}")
    finally:
        conn.close()


if __name__ == "__main__":
    try:
        init_db()
    except Exception as exc:
        print(f"[FAIL] Failed to initialise database: {exc}", file=sys.stderr)
        sys.exit(1)

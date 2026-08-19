"""
Aegis Loop — Seed the transactions table with legitimate + baseline-attack rows.

Generates:
  - 1000 legitimate transactions (is_legitimate=1, attack_family=NULL)
  - 200 baseline-attack transactions (is_legitimate=0, attack_family='baseline')

All transactions are produced through the SINGLE generate_transaction() entry
point in backend.app.engine — no independent generation logic here.

Usage:
    python scripts/seed_transactions.py

Idempotent: deletes existing transaction rows before inserting.
"""

from __future__ import annotations

import pathlib
import random
import sqlite3
import sys
import time

# Ensure the repo root is on sys.path so we can import backend.app.engine
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from backend.app.engine import (  # noqa: E402
    ACTION_TABLE,
    BASELINE_ACTION_ID,
    TRAINABLE_ACTIONS,
    generate_baseline_attack,
    generate_legitimate,
)

SEED = 42
random.seed(SEED)

NUM_LEGITIMATE = 1000
NUM_BASELINE_ATTACKS = 200


def load_users(conn: sqlite3.Connection) -> list[dict]:
    conn.row_factory = sqlite3.Row
    rows = conn.execute("SELECT * FROM users").fetchall()
    return [dict(r) for r in rows]


def load_merchants(conn: sqlite3.Connection) -> list[dict]:
    conn.row_factory = sqlite3.Row
    rows = conn.execute("SELECT * FROM merchants").fetchall()
    return [dict(r) for r in rows]


def seed_transactions(db_path: pathlib.Path) -> None:
    conn = sqlite3.connect(str(db_path))
    users = load_users(conn)
    merchants = load_merchants(conn)

    if not users or not merchants:
        print("[FAIL] No users or merchants found — run seed_entities.py first.")
        sys.exit(1)

    # Track per-user last-transaction time for realistic Poisson sequencing
    from datetime import datetime

    user_last_time: dict[str, datetime] = {
        u["id"]: datetime(2025, 1, 1) for u in users
    }

    transactions: list[dict] = []
    t0 = time.perf_counter()

    # ── Legitimate transactions ─────────────────────────────────────────
    for _ in range(NUM_LEGITIMATE):
        user = random.choice(users)
        ref = user_last_time[user["id"]]
        txn = generate_legitimate(user, merchants, reference_time=ref)
        user_last_time[user["id"]] = datetime.fromisoformat(txn["timestamp"])
        transactions.append(txn)

    # ── Baseline attack transactions ────────────────────────────────────
    for _ in range(NUM_BASELINE_ATTACKS):
        user = random.choice(users)
        ref = user_last_time[user["id"]]
        txn = generate_baseline_attack(user, merchants, reference_time=ref)
        user_last_time[user["id"]] = datetime.fromisoformat(txn["timestamp"])
        transactions.append(txn)

    elapsed = time.perf_counter() - t0

    # ── Persist ─────────────────────────────────────────────────────────
    conn.execute("DELETE FROM transactions")
    conn.executemany(
        "INSERT INTO transactions "
        "(id, user_id, merchant_id, device_id, amount, timestamp, "
        "is_legitimate, attack_family) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        [
            (
                t["id"],
                t["user_id"],
                t["merchant_id"],
                t["device_id"],
                t["amount"],
                t["timestamp"],
                t["is_legitimate"],
                t["attack_family"],
            )
            for t in transactions
        ],
    )
    conn.commit()

    # ── Verification ────────────────────────────────────────────────────
    legit_count = conn.execute(
        "SELECT COUNT(*) FROM transactions WHERE is_legitimate = 1"
    ).fetchone()[0]
    attack_count = conn.execute(
        "SELECT COUNT(*) FROM transactions WHERE attack_family = 'baseline'"
    ).fetchone()[0]
    total = conn.execute("SELECT COUNT(*) FROM transactions").fetchone()[0]

    conn.close()

    print(f"[OK] Generated {total} transactions in {elapsed:.2f}s")
    print(f"     Legitimate: {legit_count}")
    print(f"     Baseline attacks: {attack_count}")
    if elapsed < 5.0:
        print(f"[OK] Completed in {elapsed:.2f}s (< 5s requirement)")
    else:
        print(f"[WARN] Took {elapsed:.2f}s — exceeds 5s target")


if __name__ == "__main__":
    db_path = ROOT / "data" / "aegis.db"
    if not db_path.exists():
        print("[FAIL] Database not found — run init_db.py and seed_entities.py first.")
        sys.exit(1)
    seed_transactions(db_path)

"""
Aegis Loop — Decision Policy (Score Combiner)

Combines GBT predicted attack probability and Autoencoder normalized anomaly score
into a final score and discrete decision.

Formula:
  final_score = 0.6 * gbt_score + 0.4 * normalized_anomaly_score

Decision Rules:
  final_score < 0.40             -> "allow"
  0.40 <= final_score < 0.75     -> "review"
  final_score >= 0.75            -> "block"

THESE WEIGHTS AND THRESHOLDS ARE FIXED CONSTANTS.
They are defined here once and must not be duplicated or tuned live.
"""

from __future__ import annotations

import pathlib
import sqlite3
from typing import Any

from backend.app.anomaly import predict_anomaly_score
from backend.app.defense import predict_gbt_score

_ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
_DEFAULT_DB_PATH = _ROOT / "data" / "aegis.db"

# ═══════════════════════════════════════════════════════════════════════════
# Named Policy Constants (Single Source of Truth)
# ═══════════════════════════════════════════════════════════════════════════

GBT_WEIGHT: float = 0.6
ANOMALY_WEIGHT: float = 0.4

REVIEW_THRESHOLD: float = 0.40  # final_score < 0.40 -> "allow", >= 0.40 -> "review"
BLOCK_THRESHOLD: float = 0.75   # final_score >= 0.75 -> "block"

DECISION_ALLOW: str = "allow"
DECISION_REVIEW: str = "review"
DECISION_BLOCK: str = "block"


# ═══════════════════════════════════════════════════════════════════════════
# Score Combination & Decision Evaluation
# ═══════════════════════════════════════════════════════════════════════════

def combine_scores(gbt_score: float, anomaly_score: float) -> tuple[float, str]:
    """
    Combine GBT and anomaly scores into final_score and decision string.

    Parameters
    ----------
    gbt_score : float
        Predicted attack probability in [0.0, 1.0].
    anomaly_score : float
        Normalized autoencoder reconstruction error in [0.0, 1.0].

    Returns
    -------
    tuple[float, str]
        (final_score, decision) where decision is 'allow', 'review', or 'block'.
    """
    final_score = round(GBT_WEIGHT * gbt_score + ANOMALY_WEIGHT * anomaly_score, 6)

    if final_score < REVIEW_THRESHOLD:
        decision = DECISION_ALLOW
    elif final_score < BLOCK_THRESHOLD:
        decision = DECISION_REVIEW
    else:
        decision = DECISION_BLOCK

    return final_score, decision


def score_transaction_object(
    txn: dict[str, Any],
    history: list[dict[str, Any]],
    merchant_mcc_map: dict[str, str],
) -> dict[str, Any]:
    """
    Score an in-memory transaction dictionary given its prior user history.

    Returns
    -------
    dict
        {
            "gbt_score": float,
            "anomaly_score": float,
            "final_score": float,
            "decision": str,
        }
    """
    gbt_score = predict_gbt_score(txn, history, merchant_mcc_map)
    anomaly_score = predict_anomaly_score(txn, history, merchant_mcc_map)
    final_score, decision = combine_scores(gbt_score, anomaly_score)

    return {
        "gbt_score": gbt_score,
        "anomaly_score": anomaly_score,
        "final_score": final_score,
        "decision": decision,
    }


def score_transaction(
    transaction_id: str,
    db_path: str | pathlib.Path | None = None,
) -> dict[str, Any]:
    """
    Evaluate the decision policy for a stored transaction by ID.

    Parameters
    ----------
    transaction_id : str
        ID of the transaction in the `transactions` table.
    db_path : str | pathlib.Path | None
        Path to sqlite database. Defaults to `data/aegis.db`.

    Returns
    -------
    dict
        {
            "gbt_score": float,
            "anomaly_score": float,
            "final_score": float,
            "decision": str,
        }
    """
    target_db = pathlib.Path(db_path) if db_path is not None else _DEFAULT_DB_PATH

    conn = sqlite3.connect(str(target_db), timeout=30.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout = 30000;")
    try:
        # 1. Fetch target transaction
        row = conn.execute(
            "SELECT * FROM transactions WHERE id = ?", (transaction_id,)
        ).fetchone()
        if row is None:
            raise ValueError(f"Transaction with id '{transaction_id}' not found in database.")
        txn = dict(row)

        # 2. Fetch prior transactions for the same user (strictly before this timestamp)
        history_rows = conn.execute(
            "SELECT * FROM transactions WHERE user_id = ? AND timestamp < ? ORDER BY timestamp ASC",
            (txn["user_id"], txn["timestamp"]),
        ).fetchall()
        history = [dict(r) for r in history_rows]

        # 3. Fetch merchant MCC mapping
        mcc_rows = conn.execute("SELECT id, mcc FROM merchants").fetchall()
        merchant_mcc_map = {r["id"]: r["mcc"] for r in mcc_rows}

    finally:
        conn.close()

    return score_transaction_object(txn, history, merchant_mcc_map)

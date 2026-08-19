"""
Aegis Loop — Train the Baseline Defense (GBT Classifier)

Trains a GradientBoostingClassifier on the 6-feature pipeline using ONLY
labeled legitimate vs. baseline-attack transactions.  No held-out evaluation
data, no adaptive-round data.

Evaluation Methodology:
  - Chronological 80/20 temporal split.
  - Transactions sorted strictly by timestamp.
  - Training features computed strictly from the first 80% of transactions.
  - Validation features computed from the remaining 20% of transactions,
    using historical transactions available prior to each validation event.
  - Zero cross-contamination between validation and training feature matrices.

THIS IS THE ONLY PLACE the baseline GBT model is trained.  It must never be
retrained elsewhere in the codebase — the whole point is to compare this
frozen baseline against the adaptive defense.

Outputs:
  - backend/models/baseline_gbt.joblib   (serialized model)
  - Prints precision / recall / F1 on the temporal validation split

Usage:
    python scripts/train_baseline_gbt.py
"""

from __future__ import annotations

import pathlib
import sqlite3
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import joblib
import numpy as np
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.metrics import classification_report, precision_recall_fscore_support

from backend.app.features import FEATURE_NAMES, compute_features

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
DB_PATH = ROOT / "data" / "aegis.db"
MODEL_DIR = ROOT / "backend" / "models"
MODEL_PATH = MODEL_DIR / "baseline_gbt.joblib"
RANDOM_STATE = 42
TRAIN_RATIO = 0.80  # 80/20 chronological temporal split


# ---------------------------------------------------------------------------
# Data loading
# ---------------------------------------------------------------------------

def load_transactions(conn: sqlite3.Connection) -> list[dict]:
    """Load only legitimate and baseline-attack transactions (no adaptive)."""
    conn.row_factory = sqlite3.Row
    rows = conn.execute(
        "SELECT * FROM transactions "
        "WHERE is_legitimate = 1 OR attack_family = 'baseline' "
        "ORDER BY timestamp ASC"
    ).fetchall()
    return [dict(r) for r in rows]


def load_merchant_mcc_map(conn: sqlite3.Connection) -> dict[str, str]:
    """Build the merchant_id → MCC lookup from the merchants table."""
    conn.row_factory = sqlite3.Row
    rows = conn.execute("SELECT id, mcc FROM merchants").fetchall()
    return {r["id"]: r["mcc"] for r in rows}


# ---------------------------------------------------------------------------
# Feature matrix construction (leak-free, chronological)
# ---------------------------------------------------------------------------

def build_feature_matrix(
    transactions: list[dict],
    mcc_map: dict[str, str],
    initial_user_history: dict[str, list[dict]] | None = None,
) -> tuple[np.ndarray, np.ndarray, dict[str, list[dict]]]:
    """
    For each transaction in chronological order, compute the 6 features
    using preceding transactions by the same user as history.

    Parameters
    ----------
    transactions : list[dict]
        Chronologically sorted list of transactions.
    mcc_map : dict[str, str]
        Merchant ID to MCC lookup.
    initial_user_history : dict[str, list[dict]] | None
        Prior history to seed the accumulator (e.g. training history when
        evaluating validation transactions).

    Returns
    -------
    (X, y, user_history) where:
      X is (n_samples, 6) float array
      y is (n_samples,) int array  (0 = legitimate, 1 = attack)
      user_history is updated mapping of user_id -> list of transactions
    """
    # Defensive sort by timestamp
    txns_sorted = sorted(transactions, key=lambda t: t["timestamp"])

    user_history: dict[str, list[dict]] = (
        {uid: list(hist) for uid, hist in initial_user_history.items()}
        if initial_user_history is not None
        else {}
    )

    X_rows: list[list[float]] = []
    y_labels: list[int] = []

    for txn in txns_sorted:
        uid = txn["user_id"]
        history = user_history.get(uid, [])

        feats = compute_features(txn, history, mcc_map)
        X_rows.append([feats[name] for name in FEATURE_NAMES])

        # Label: 0 = legitimate, 1 = attack
        label = 0 if txn["is_legitimate"] == 1 else 1
        y_labels.append(label)

        # Append this transaction to the user's history for future txns
        if uid not in user_history:
            user_history[uid] = []
        user_history[uid].append(txn)

    return (
        np.array(X_rows, dtype=np.float64),
        np.array(y_labels, dtype=np.int32),
        user_history,
    )


# ---------------------------------------------------------------------------
# Training
# ---------------------------------------------------------------------------

def train() -> None:
    print("=" * 60)
    print("TRAINING BASELINE DEFENSE (GBT) - TEMPORAL SPLIT")
    print("=" * 60)

    conn = sqlite3.connect(str(DB_PATH))
    transactions = load_transactions(conn)
    mcc_map = load_merchant_mcc_map(conn)
    conn.close()

    transactions.sort(key=lambda t: t["timestamp"])
    total_txns = len(transactions)

    n_legit = sum(1 for t in transactions if t["is_legitimate"] == 1)
    n_attack = sum(1 for t in transactions if t["is_legitimate"] == 0)
    print(f"\nData: {total_txns} transactions "
          f"({n_legit} legitimate, {n_attack} baseline-attack)")

    # Chronological 80/20 temporal split
    cutoff = int(total_txns * TRAIN_RATIO)
    train_txns = transactions[:cutoff]
    val_txns = transactions[cutoff:]

    print(f"\nTemporal Split (80/20):")
    print(f"  Train : {len(train_txns)} transactions "
          f"({train_txns[0]['timestamp']} -> {train_txns[-1]['timestamp']})")
    print(f"  Val   : {len(val_txns)} transactions "
          f"({val_txns[0]['timestamp']} -> {val_txns[-1]['timestamp']})")

    assert train_txns[-1]["timestamp"] <= val_txns[0]["timestamp"], (
        "Temporal split boundary violation!"
    )

    # 1. Build training features strictly from training transactions
    t0 = time.perf_counter()
    X_train, y_train, train_history = build_feature_matrix(
        train_txns, mcc_map, initial_user_history=None
    )

    # 2. Build validation features using history available up to each val txn
    X_val, y_val, _ = build_feature_matrix(
        val_txns, mcc_map, initial_user_history=train_history
    )
    feat_time = time.perf_counter() - t0
    print(f"Feature matrices built in {feat_time:.2f}s:")
    print(f"  X_train: {X_train.shape} (legit={sum(y_train==0)}, attack={sum(y_train==1)})")
    print(f"  X_val  : {X_val.shape} (legit={sum(y_val==0)}, attack={sum(y_val==1)})")

    # Train GBT (unchanged architecture)
    clf = GradientBoostingClassifier(
        n_estimators=100,
        max_depth=4,
        learning_rate=0.1,
        subsample=0.8,
        random_state=RANDOM_STATE,
    )
    t0 = time.perf_counter()
    clf.fit(X_train, y_train)
    train_time = time.perf_counter() - t0
    print(f"Trained in {train_time:.2f}s")

    # Evaluate on temporal validation split
    y_pred = clf.predict(X_val)
    y_proba = clf.predict_proba(X_val)[:, 1]  # gbt_score = P(attack)

    precision, recall, f1, _ = precision_recall_fscore_support(
        y_val, y_pred, average="binary", pos_label=1,
    )

    print(f"\n{'-' * 40}")
    print("Validation metrics on temporal split (attack = positive class):")
    print(f"  Precision : {precision:.4f}")
    print(f"  Recall    : {recall:.4f}")
    print(f"  F1        : {f1:.4f}")
    print(f"{'-' * 40}")
    print("\nFull classification report:")
    print(classification_report(
        y_val, y_pred,
        target_names=["legitimate", "attack"],
    ))

    # Feature importances
    print("Feature importances:")
    for name, importance in sorted(
        zip(FEATURE_NAMES, clf.feature_importances_),
        key=lambda x: x[1],
        reverse=True,
    ):
        print(f"  {name:40s} {importance:.4f}")

    # Serialize model
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump(clf, MODEL_PATH)
    print(f"\n[OK] Model saved to {MODEL_PATH}")
    print(f"     File size: {MODEL_PATH.stat().st_size / 1024:.1f} KB")

    # Quick sanity check: reload and verify predict_proba works
    clf_reloaded = joblib.load(MODEL_PATH)
    sample_score = clf_reloaded.predict_proba(X_val[:1])[:, 1][0]
    print(f"[OK] Reload check: predict_proba on 1 sample -> gbt_score = {sample_score:.4f}")


if __name__ == "__main__":
    train()

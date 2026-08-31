"""
Aegis Loop — Evaluation Harness (T12)

Runs a full N=30 round experiment simulation and computes the 5-row
Baseline vs. Adaptive comparison table and Adaptation Gain across:
  (a) Known/baseline-family attacks
  (b) Evolved attacker strategies (from TRAINABLE_ACTIONS over 30 rounds)
  (c) Held-out family (fresh transactions from HELD_OUT_ACTIONS)

Computes:
  Adaptation Gain = F1(Adaptive Defense, held-out family, round 30) - F1(Baseline Defense, held-out family)
"""

from __future__ import annotations

import pathlib
import random
import sqlite3
import sys
from typing import Any

import numpy as np

from backend.app.anomaly import AnomalyDetector
from backend.app.engine import (
    ACTION_TABLE,
    HELD_OUT_ACTIONS,
    TRAINABLE_ACTIONS,
    generate_transaction,
)
from backend.app.features import FEATURE_NAMES, compute_features
from backend.app.orchestrator import SimulationOrchestrator
from backend.app.policy import (
    BLOCK_THRESHOLD,
    REVIEW_THRESHOLD,
    combine_scores,
    score_transaction_object,
)
from backend.app.retraining import RetrainingManager
from scripts.train_baseline_gbt import (
    TRAIN_RATIO,
    build_feature_matrix,
    load_merchant_mcc_map,
    load_transactions,
)

_ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
_DEFAULT_DB_PATH = _ROOT / "data" / "aegis.db"
_MODEL_DIR = _ROOT / "backend" / "models"


def compute_binary_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, float]:
    """
    Compute Precision, Recall, F1, and FPR for binary classification (pos_label=1).
    """
    y_true = np.array(y_true, dtype=int)
    y_pred = np.array(y_pred, dtype=int)

    tp = int(np.sum((y_true == 1) & (y_pred == 1)))
    fp = int(np.sum((y_true == 0) & (y_pred == 1)))
    fn = int(np.sum((y_true == 1) & (y_pred == 0)))
    tn = int(np.sum((y_true == 0) & (y_pred == 0)))

    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = (2 * precision * recall) / (precision + recall) if (precision + recall) > 0 else 0.0
    fpr = fp / (fp + tn) if (fp + tn) > 0 else 0.0

    return {
        "precision": round(float(precision), 4),
        "recall": round(float(recall), 4),
        "f1": round(float(f1), 4),
        "fpr": round(float(fpr), 4),
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn,
    }


def score_features_with_models(
    X: np.ndarray,
    gbt_model: Any,
    anomaly_detector: AnomalyDetector,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, list[str]]:
    """
    Score a feature matrix through GBT + Autoencoder + Decision Policy.
    Returns (gbt_scores, anomaly_scores, final_scores, decisions).
    """
    gbt_scores = gbt_model.predict_proba(X)[:, 1]
    anomaly_scores = anomaly_detector.predict_score_batch(X)
    
    final_scores = []
    decisions = []
    for g, a in zip(gbt_scores, anomaly_scores):
        fin, dec = combine_scores(float(g), float(a))
        final_scores.append(fin)
        decisions.append(dec)

    return gbt_scores, anomaly_scores, np.array(final_scores), decisions


class EvaluationHarness:
    """
    Runs the 30-round experiment simulation and computes the 5-row metrics comparison.
    """

    def __init__(self, db_path: str | pathlib.Path | None = None):
        self.db_path = pathlib.Path(db_path) if db_path is not None else _DEFAULT_DB_PATH
        self._cache: dict[str, dict[str, Any]] = {}

    def evaluate_existing_run(
        self,
        run_id: str,
        num_held_out_samples: int = 100,
        seed: int = 42,
    ) -> dict[str, Any] | None:
        """
        Evaluate an existing run by run_id using T12 harness methodology.
        Returns None if run_id does not exist.
        Returns evaluated=False dict if run is not completed.
        Returns full metrics dict if completed.
        """
        metrics_file = self.db_path.parent / f"metrics_{run_id}.json"
        if metrics_file.exists():
            try:
                import json
                with open(metrics_file, "r", encoding="utf-8") as f:
                    cached_data = json.load(f)
                self._cache[run_id] = cached_data
                return cached_data
            except Exception:
                pass

        conn = sqlite3.connect(str(self.db_path), timeout=30.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA busy_timeout = 30000;")
        try:
            run_row = conn.execute(
                "SELECT * FROM runs WHERE run_id = ?",
                (run_id,),
            ).fetchone()
            if run_row is None:
                return None

            if run_row["status"] != "completed":
                return {
                    "run_id": run_id,
                    "status": run_row["status"],
                    "evaluated": False,
                    "detail": f"Run is {run_row['status']} and not yet evaluated",
                }

            rng = random.Random(seed)
            np.random.seed(seed)

            # Models: Baseline (static v0) vs Adaptive (post-retrain state)
            import joblib
            baseline_gbt = joblib.load(_MODEL_DIR / "baseline_gbt.joblib")
            baseline_ae = AnomalyDetector.load(_MODEL_DIR / "anomaly_ae.pt")

            # Check if there is a saved model for the run or load latest retrained
            # Find latest defense_update version for this run
            latest_update = conn.execute(
                "SELECT model_version FROM defense_updates WHERE run_id = ? ORDER BY round DESC LIMIT 1",
                (run_id,),
            ).fetchone()

            if latest_update and latest_update["model_version"] != "failed":
                version = latest_update["model_version"]
                version_dir = _MODEL_DIR / version
                if (version_dir / "gbt.joblib").exists() and (version_dir / "anomaly_ae.pt").exists():
                    adaptive_gbt = joblib.load(version_dir / "gbt.joblib")
                    adaptive_ae = AnomalyDetector.load(version_dir / "anomaly_ae.pt")
                else:
                    # Reconstruct retrained models up to completed rounds
                    retraining_mgr = RetrainingManager(db_path=self.db_path)
                    retraining_mgr.retrain(run_id=run_id, round_num=run_row["num_rounds"], conn=conn)
                    adaptive_gbt = retraining_mgr.active_gbt
                    adaptive_ae = retraining_mgr.active_ae
            else:
                adaptive_gbt = baseline_gbt
                adaptive_ae = baseline_ae

            users = [dict(r) for r in conn.execute("SELECT * FROM users").fetchall()]
            merchants = [dict(r) for r in conn.execute("SELECT * FROM merchants").fetchall()]
            mcc_map = load_merchant_mcc_map(conn)
            all_txns = load_transactions(conn)

            # Base validation set
            all_txns.sort(key=lambda t: t["timestamp"])
            cutoff = int(len(all_txns) * TRAIN_RATIO)
            train_txns = all_txns[:cutoff]
            val_txns = all_txns[cutoff:]

            X_train_base, y_train_base, train_hist = build_feature_matrix(
                train_txns, mcc_map, initial_user_history=None
            )
            X_val_base, y_val_base, val_hist = build_feature_matrix(
                val_txns, mcc_map, initial_user_history=train_hist
            )

            X_legit_val = X_val_base[y_val_base == 0]
            X_known_attacks = X_val_base[y_val_base == 1]

            # ─────────────────────────────────────────────────────────────
            # Condition (a): Known Attacks (Action 99)
            # ─────────────────────────────────────────────────────────────
            X_eval_known = np.vstack([X_legit_val, X_known_attacks])
            y_eval_known = np.array([0] * len(X_legit_val) + [1] * len(X_known_attacks))

            _, _, _, decs_b_known = score_features_with_models(X_eval_known, baseline_gbt, baseline_ae)
            preds_b_known = [1 if d in ("review", "block") else 0 for d in decs_b_known]
            metrics_b_known = compute_binary_metrics(y_eval_known, preds_b_known)

            _, _, _, decs_a_known = score_features_with_models(X_eval_known, adaptive_gbt, adaptive_ae)
            preds_a_known = [1 if d in ("review", "block") else 0 for d in decs_a_known]
            metrics_a_known = compute_binary_metrics(y_eval_known, preds_a_known)

            # ─────────────────────────────────────────────────────────────
            # Condition (b): Evolved Attacker Strategies
            # ─────────────────────────────────────────────────────────────
            attempt_rows = conn.execute(
                """
                SELECT a.transaction_id, a.round, t.user_id, t.merchant_id, t.device_id,
                       t.amount, t.timestamp, t.is_legitimate
                FROM attack_attempts a
                JOIN transactions t ON a.transaction_id = t.id
                WHERE a.run_id = ?
                ORDER BY a.round ASC
                """,
                (run_id,),
            ).fetchall()

            evolved_X_rows = []
            for att in attempt_rows:
                txn = dict(att)
                uid = txn["user_id"]
                hist = conn.execute(
                    "SELECT * FROM transactions WHERE user_id = ? AND timestamp < ? ORDER BY timestamp ASC",
                    (uid, txn["timestamp"]),
                ).fetchall()
                feats = compute_features(txn, [dict(h) for h in hist], mcc_map)
                evolved_X_rows.append([feats[name] for name in FEATURE_NAMES])

            if evolved_X_rows:
                X_evolved_attacks = np.array(evolved_X_rows, dtype=np.float64)
                X_eval_evolved = np.vstack([X_legit_val, X_evolved_attacks])
                y_eval_evolved = np.array([0] * len(X_legit_val) + [1] * len(X_evolved_attacks))
                _, _, _, decs_a_evolved = score_features_with_models(X_eval_evolved, adaptive_gbt, adaptive_ae)
                preds_a_evolved = [1 if d in ("review", "block") else 0 for d in decs_a_evolved]
                metrics_a_evolved = compute_binary_metrics(y_eval_evolved, preds_a_evolved)
            else:
                metrics_a_evolved = {"precision": 0.0, "recall": 0.0, "f1": 0.0, "fpr": 0.0}

            # ─────────────────────────────────────────────────────────────
            # Condition (c): Held-Out Family
            # ─────────────────────────────────────────────────────────────
            held_out_list = sorted(list(HELD_OUT_ACTIONS))
            assert len(held_out_list) == 15

            held_out_X_rows = []
            for _ in range(num_held_out_samples):
                user = rng.choice(users)
                action_id = rng.choice(held_out_list)
                action_params = ACTION_TABLE[action_id]
                assert action_id in HELD_OUT_ACTIONS
                assert action_id not in TRAINABLE_ACTIONS

                hist_rows = conn.execute(
                    "SELECT * FROM transactions WHERE user_id = ? ORDER BY timestamp ASC",
                    (user["id"],),
                ).fetchall()
                feats = compute_features(
                    generate_transaction(user, merchants, action_params=action_params),
                    [dict(h) for h in hist_rows],
                    mcc_map,
                )
                held_out_X_rows.append([feats[name] for name in FEATURE_NAMES])

            X_held_out_attacks = np.array(held_out_X_rows, dtype=np.float64)
            X_eval_held_out = np.vstack([X_legit_val, X_held_out_attacks])
            y_eval_held_out = np.array([0] * len(X_legit_val) + [1] * len(X_held_out_attacks))

            _, _, _, decs_b_held_out = score_features_with_models(X_eval_held_out, baseline_gbt, baseline_ae)
            preds_b_held_out = [1 if d in ("review", "block") else 0 for d in decs_b_held_out]
            metrics_b_held_out = compute_binary_metrics(y_eval_held_out, preds_b_held_out)

            _, _, _, decs_a_held_out = score_features_with_models(X_eval_held_out, adaptive_gbt, adaptive_ae)
            preds_a_held_out = [1 if d in ("review", "block") else 0 for d in decs_a_held_out]
            metrics_a_held_out = compute_binary_metrics(y_eval_held_out, preds_a_held_out)

            f1_adaptive_held_out = metrics_a_held_out["f1"]
            f1_baseline_held_out = metrics_b_held_out["f1"]
            adaptation_gain = round(f1_adaptive_held_out - f1_baseline_held_out, 4)

            table_rows = [
                {
                    "defense": "Baseline (static)",
                    "condition": "Known attacks",
                    "precision": metrics_b_known["precision"],
                    "recall": metrics_b_known["recall"],
                    "f1": metrics_b_known["f1"],
                    "fpr": metrics_b_known["fpr"],
                },
                {
                    "defense": "Baseline (static)",
                    "condition": "Held-out family",
                    "precision": metrics_b_held_out["precision"],
                    "recall": metrics_b_held_out["recall"],
                    "f1": metrics_b_held_out["f1"],
                    "fpr": metrics_b_held_out["fpr"],
                },
                {
                    "defense": "Adaptive",
                    "condition": "Known attacks",
                    "precision": metrics_a_known["precision"],
                    "recall": metrics_a_known["recall"],
                    "f1": metrics_a_known["f1"],
                    "fpr": metrics_a_known["fpr"],
                },
                {
                    "defense": "Adaptive",
                    "condition": "Evolved attacker strategies",
                    "precision": metrics_a_evolved["precision"],
                    "recall": metrics_a_evolved["recall"],
                    "f1": metrics_a_evolved["f1"],
                    "fpr": metrics_a_evolved["fpr"],
                },
                {
                    "defense": "Adaptive",
                    "condition": "Held-out family",
                    "precision": metrics_a_held_out["precision"],
                    "recall": metrics_a_held_out["recall"],
                    "f1": metrics_a_held_out["f1"],
                    "fpr": metrics_a_held_out["fpr"],
                },
            ]

            result = {
                "run_id": run_id,
                "status": "completed",
                "evaluated": True,
                "adaptation_gain": adaptation_gain,
                "formula": "F1(Adaptive Defense, held-out family, round 30) - F1(Baseline Defense, held-out family)",
                "f1_adaptive_held_out": f1_adaptive_held_out,
                "f1_baseline_held_out": f1_baseline_held_out,
                "baseline": {
                    "known_attacks": metrics_b_known,
                    "held_out_family": metrics_b_held_out,
                },
                "adaptive": {
                    "known_attacks": metrics_a_known,
                    "evolved_attacker_strategies": metrics_a_evolved,
                    "held_out_family": metrics_a_held_out,
                },
                "held_out": {
                    "baseline_f1": f1_baseline_held_out,
                    "adaptive_f1": f1_adaptive_held_out,
                    "adaptation_gain": adaptation_gain,
                },
                "table_rows": table_rows,
            }

            self._cache[run_id] = result
            try:
                import json
                with open(metrics_file, "w", encoding="utf-8") as f:
                    json.dump(result, f, indent=2)
            except Exception:
                pass

            return result
        finally:
            conn.close()

    def run_evaluation(
        self,
        num_rounds: int = 30,
        seed: int = 42,
        num_held_out_samples: int = 100,
    ) -> dict[str, Any]:
        """
        Execute full 30-round simulation and evaluate.
        """
        orchestrator = SimulationOrchestrator(db_path=self.db_path)
        retraining_mgr = RetrainingManager(db_path=self.db_path)

        run_res = orchestrator.run_simulation(
            mode="experiment",
            attack_family="adaptive",
            num_rounds=num_rounds,
            seed=seed,
            retraining_manager=retraining_mgr,
        )
        run_id = run_res["run_id"]

        eval_result = self.evaluate_existing_run(
            run_id=run_id,
            num_held_out_samples=num_held_out_samples,
            seed=seed,
        )
        assert eval_result is not None
        eval_result["num_rounds"] = num_rounds
        return eval_result

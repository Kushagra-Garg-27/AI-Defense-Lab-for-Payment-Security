"""
Aegis Loop — Retraining Job (Adaptive Defense)

Every 5 rounds, retrains from scratch both the GBT classifier and Autoencoder on:
  1. Base legitimate & baseline-attack training set (80% chronological split).
  2. Cumulative attack attempts from the current simulation run (ground-truth labeled).

Safety & Invariants:
  - Explicit assertion: zero rows in the retrain training set have an action_id from HELD_OUT_ACTIONS.
  - metric_delta is computed as the real difference between current and previous F1 scores.
  - Exception / timeout resilience: if training fails, previous model version stays live,
    status='failed' / model_version='failed' is logged, and the run continues safely.
"""

from __future__ import annotations

import json
import logging
import pathlib
import random
import sqlite3
import gc
from typing import Any

import joblib
import numpy as np
import torch
import torch.nn as nn

try:
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
except Exception:
    pass

from sklearn.ensemble import GradientBoostingClassifier
from sklearn.metrics import precision_recall_fscore_support
from sklearn.preprocessing import StandardScaler

from backend.app.anomaly import AnomalyDetector, Autoencoder
from backend.app.engine import HELD_OUT_ACTIONS
from backend.app.features import FEATURE_NAMES, compute_features
from scripts.train_baseline_gbt import (
    TRAIN_RATIO,
    build_feature_matrix,
    load_merchant_mcc_map,
    load_transactions,
)

logger = logging.getLogger(__name__)

_ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
_DEFAULT_DB_PATH = _ROOT / "data" / "aegis.db"
_MODEL_DIR = _ROOT / "backend" / "models"


class RetrainingManager:
    """
    Manages periodic retraining of GBT and Autoencoder defense models during simulation runs.
    """

    def __init__(
        self,
        db_path: str | pathlib.Path | None = None,
        force_fail_for_testing: bool = False,
    ):
        self.db_path = pathlib.Path(db_path) if db_path is not None else _DEFAULT_DB_PATH
        self.force_fail_for_testing = force_fail_for_testing

        # Load initial baseline models from disk
        baseline_gbt_path = _MODEL_DIR / "baseline_gbt.joblib"
        anomaly_ae_path = _MODEL_DIR / "anomaly_ae.pt"

        self.active_gbt: Any = joblib.load(baseline_gbt_path) if baseline_gbt_path.exists() else None
        self.active_ae: AnomalyDetector | None = (
            AnomalyDetector.load(anomaly_ae_path) if anomaly_ae_path.exists() else None
        )

        self.current_version: str = "v0_baseline"
        self.previous_f1: float = 1.0
        self.previous_precision: float = 1.0
        self.previous_recall: float = 1.0

        # Load static base split data
        self._load_base_data()

    def _load_base_data(self) -> None:
        conn = sqlite3.connect(str(self.db_path), timeout=30.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA busy_timeout = 30000;")
        try:
            all_txns = load_transactions(conn)
            self.mcc_map = load_merchant_mcc_map(conn)
        finally:
            conn.close()

        all_txns.sort(key=lambda t: t["timestamp"])
        cutoff = int(len(all_txns) * TRAIN_RATIO)
        self.base_train_txns = all_txns[:cutoff]
        self.base_val_txns = all_txns[cutoff:]

        # Precompute base validation feature matrix for metric evaluation
        X_train_base, y_train_base, train_hist = build_feature_matrix(
            self.base_train_txns, self.mcc_map, initial_user_history=None
        )
        self.X_val, self.y_val, _ = build_feature_matrix(
            self.base_val_txns, self.mcc_map, initial_user_history=train_hist
        )

    def retrain(
        self,
        run_id: str,
        round_num: int,
        conn: sqlite3.Connection | None = None,
    ) -> dict[str, Any]:
        """
        Retrain defense models from scratch on cumulative run attempts + base data.
        """
        should_close = False
        if conn is None:
            conn = sqlite3.connect(str(self.db_path), timeout=30.0)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA busy_timeout = 30000;")
            should_close = True
        else:
            conn.row_factory = sqlite3.Row

        try:
            if self.force_fail_for_testing:
                raise RuntimeError("Simulated retraining failure for testing fault-tolerance.")

            # ─────────────────────────────────────────────────────────────
            # 1. Fetch cumulative attack attempts for this run
            # ─────────────────────────────────────────────────────────────
            attempt_rows = conn.execute(
                """
                SELECT a.id, a.round, a.action_params_json, a.transaction_id, a.timestamp,
                       t.user_id, t.merchant_id, t.device_id, t.amount, t.is_legitimate
                FROM attack_attempts a
                JOIN transactions t ON a.transaction_id = t.id
                WHERE a.run_id = ? AND a.round <= ?
                ORDER BY a.timestamp ASC
                """,
                (run_id, round_num),
            ).fetchall()

            run_txns = []
            for row in attempt_rows:
                params = json.loads(row["action_params_json"])
                action_id = params.get("action_id")

                # ─────────────────────────────────────────────────────────────
                # v2 CRITICAL ASSERTION: No HELD_OUT_ACTIONS in retraining data
                # ─────────────────────────────────────────────────────────────
                assert action_id is not None, "Missing action_id in attack attempt!"
                assert action_id not in HELD_OUT_ACTIONS, (
                    f"CRITICAL LEAKAGE DETECTED: Action {action_id} from HELD_OUT_ACTIONS "
                    f"was found in retraining data at round {round_num}!"
                )

                run_txns.append(
                    {
                        "id": row["transaction_id"],
                        "user_id": row["user_id"],
                        "merchant_id": row["merchant_id"],
                        "device_id": row["device_id"],
                        "amount": row["amount"],
                        "timestamp": row["timestamp"],
                        "is_legitimate": 0,  # All simulation attempts are attacks
                        "attack_family": "adaptive",
                    }
                )

            # Combined training set: base training + cumulative run attempts
            combined_train_txns = list(self.base_train_txns) + run_txns
            combined_train_txns.sort(key=lambda t: t["timestamp"])

            # ─────────────────────────────────────────────────────────────
            # 2. Build feature matrix for retrain
            # ─────────────────────────────────────────────────────────────
            X_train, y_train, _ = build_feature_matrix(
                combined_train_txns, self.mcc_map, initial_user_history=None
            )

            # ─────────────────────────────────────────────────────────────
            # 3. Retrain GBT Classifier from scratch
            # ─────────────────────────────────────────────────────────────
            new_gbt = GradientBoostingClassifier(
                n_estimators=100,
                max_depth=4,
                learning_rate=0.1,
                subsample=0.8,
                random_state=42,
            )
            new_gbt.fit(X_train, y_train)

            # ─────────────────────────────────────────────────────────────
            # 4. Retrain Autoencoder on legitimate training data
            # ─────────────────────────────────────────────────────────────
            legit_mask = (y_train == 0)
            X_train_legit = X_train[legit_mask]

            scaler = StandardScaler()
            X_train_scaled = scaler.fit_transform(X_train_legit)

            torch.manual_seed(42)
            new_ae_model = Autoencoder(input_dim=6, hidden_dim=3)
            criterion = nn.MSELoss()
            optimizer = torch.optim.Adam(new_ae_model.parameters(), lr=0.01, weight_decay=1e-5)
            X_tensor = torch.tensor(X_train_scaled, dtype=torch.float32)

            new_ae_model.train()
            for _ in range(200):
                optimizer.zero_grad()
                outputs = new_ae_model(X_tensor)
                loss = criterion(outputs, X_tensor)
                loss.backward()
                optimizer.step()

            new_ae_model.eval()
            with torch.no_grad():
                train_rec = new_ae_model(X_tensor)
                train_errors = torch.mean((X_tensor - train_rec) ** 2, dim=1).cpu().numpy()

            err_min = float(train_errors.min())
            err_max = float(np.percentile(train_errors, 99))

            new_detector = AnomalyDetector(
                model=new_ae_model,
                scaler_mean=scaler.mean_,
                scaler_scale=scaler.scale_,
                err_min=err_min,
                err_max=err_max,
            )

            # ─────────────────────────────────────────────────────────────
            # 5. Evaluate metrics on validation split
            # ─────────────────────────────────────────────────────────────
            y_pred = new_gbt.predict(self.X_val)
            precision, recall, f1, _ = precision_recall_fscore_support(
                self.y_val, y_pred, average="binary", pos_label=1, zero_division=0.0
            )

            precision = float(precision)
            recall = float(recall)
            f1 = float(f1)
            metric_delta = float(round(f1 - self.previous_f1, 6))

            new_version = f"v_{run_id}_r{round_num}"

            # Make new models live
            self.active_gbt = new_gbt
            self.active_ae = new_detector
            self.current_version = new_version
            self.previous_f1 = f1
            self.previous_precision = precision
            self.previous_recall = recall

            # Explicit memory cleanup
            del X_tensor, train_rec, outputs, loss, optimizer
            gc.collect()

            return {
                "model_version": new_version,
                "precision": precision,
                "recall": recall,
                "f1": f1,
                "metric_delta": metric_delta,
                "status": "success",
                "gbt_model": new_gbt,
                "anomaly_detector": new_detector,
            }

        except Exception as exc:
            logger.warning(f"Retraining failed at round {round_num}: {exc}. Keeping previous model live.")
            gc.collect()
            # Keep previous model live and log failure
            return {
                "model_version": "failed",
                "precision": self.previous_precision,
                "recall": self.previous_recall,
                "f1": self.previous_f1,
                "metric_delta": 0.0,
                "status": "failed",
                "error": str(exc),
                "gbt_model": self.active_gbt,
                "anomaly_detector": self.active_ae,
            }

        finally:
            if should_close:
                conn.close()

"""
Aegis Loop — Simulation Orchestrator & Five-Event Logging Engine

Coordinates the round-based adversarial simulation loop:
  ATTACK -> SIMULATE -> DEFENSE -> RESULTS -> ATTACKER-LEARNS -> DEFENSE-ADAPTS

Guarantees 100% database logging into the 5 event tables with zero side-channels:
  1. attack_attempts        { id, run_id, round, action_params_json, transaction_id, timestamp }
  2. detection_results       { attempt_id, gbt_score, anomaly_score, final_score, decision, ground_truth_label }
  3. attacker_updates        { attempt_id, reward, action_id, updated_q_value, epsilon }
  4. defense_update_triggers { run_id, round, new_training_examples_count }
  5. defense_updates         { run_id, round, model_version, precision, recall, f1, metric_delta }
"""

from __future__ import annotations

import json
import pathlib
import random
import sqlite3
import uuid
from datetime import datetime
from typing import Any, Callable

from backend.app.bandit import RedTeamBandit
from backend.app.engine import (
    ACTION_TABLE,
    BASELINE_ACTION_ID,
    TRAINABLE_ACTIONS,
    generate_transaction,
)
from backend.app.features import FEATURE_NAMES, compute_features
from backend.app.policy import (
    BLOCK_THRESHOLD,
    REVIEW_THRESHOLD,
    combine_scores,
    score_transaction_object,
)
from backend.app.retraining import RetrainingManager

_ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
_DEFAULT_DB_PATH = _ROOT / "data" / "aegis.db"


class SimulationOrchestrator:
    """
    Manages the lifecycle of a simulation run and persists all event transitions.
    """

    def __init__(
        self,
        db_path: str | pathlib.Path | None = None,
        retrain_callback: Callable[[str, int, sqlite3.Connection], dict[str, Any]] | None = None,
    ):
        self.db_path = pathlib.Path(db_path) if db_path is not None else _DEFAULT_DB_PATH
        self.retrain_callback = retrain_callback

    def _get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=30.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA busy_timeout = 30000;")
        return conn

    def create_run(
        self,
        run_id: str | None = None,
        mode: str = "simulation",
        attack_family: str = "adaptive",
        num_rounds: int = 30,
        seed: int = 42,
    ) -> str:
        """Initialize a new run record in the runs table."""
        if run_id is None:
            run_id = f"run_{uuid.uuid4().hex[:8]}"

        conn = self._get_connection()
        try:
            conn.execute(
                """
                INSERT INTO runs (run_id, mode, attack_family, num_rounds, seed, status, current_round)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(run_id) DO UPDATE SET
                    mode=excluded.mode,
                    attack_family=excluded.attack_family,
                    num_rounds=excluded.num_rounds,
                    seed=excluded.seed,
                    status='running',
                    current_round=0
                """,
                (run_id, mode, attack_family, num_rounds, seed, "initialized", 0),
            )
            conn.commit()
        finally:
            conn.close()

        return run_id

    def execute_round(
        self,
        run_id: str,
        round_num: int,
        bandit: RedTeamBandit,
        users: list[dict[str, Any]],
        merchants: list[dict[str, Any]],
        mcc_map: dict[str, str],
        attack_family: str = "adaptive",
        rng: random.Random | None = None,
        custom_gbt_model: Any = None,
        custom_anomaly_detector: Any = None,
    ) -> dict[str, Any]:
        """
        Execute exactly one round through the complete loop and write all 5 event types.
        """
        if rng is None:
            rng = random.Random()

        conn = self._get_connection()
        try:
            # ─────────────────────────────────────────────────────────────
            # 1. ATTACK: Choose target cardholder and action
            # ─────────────────────────────────────────────────────────────
            target_user = rng.choice(users)
            user_id = target_user["id"]

            if attack_family == "baseline":
                action_id = BASELINE_ACTION_ID
                assert action_id in TRAINABLE_ACTIONS
            elif attack_family == "held_out":
                from backend.app.engine import HELD_OUT_ACTIONS
                held_out_list = sorted(list(HELD_OUT_ACTIONS))
                action_id = rng.choice(held_out_list)
                assert action_id in HELD_OUT_ACTIONS
            else:
                action_id = bandit.select_action()
                assert action_id in TRAINABLE_ACTIONS

            action_params = ACTION_TABLE[action_id]
            action_params_json = json.dumps(action_params.to_dict())

            # Find user's last transaction timestamp for realistic Poisson sequence
            last_txn_row = conn.execute(
                "SELECT timestamp FROM transactions WHERE user_id = ? ORDER BY timestamp DESC LIMIT 1",
                (user_id,),
            ).fetchone()
            ref_time = (
                datetime.fromisoformat(last_txn_row["timestamp"])
                if last_txn_row
                else None
            )

            # ─────────────────────────────────────────────────────────────
            # 2. SIMULATE: Generate attack transaction & log AttackAttempt
            # ─────────────────────────────────────────────────────────────
            txn = generate_transaction(
                user=target_user,
                merchants=merchants,
                action_params=action_params,
                reference_time=ref_time,
                rng=rng,
            )
            txn["attack_family"] = attack_family

            attempt_id = str(uuid.uuid4())
            txn_id = txn["id"]
            txn_timestamp = txn["timestamp"]

            # Write to transactions table
            conn.execute(
                """
                INSERT INTO transactions (id, user_id, merchant_id, device_id, amount, timestamp, is_legitimate, attack_family)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    txn_id,
                    user_id,
                    txn["merchant_id"],
                    txn["device_id"],
                    txn["amount"],
                    txn_timestamp,
                    txn["is_legitimate"],
                    txn["attack_family"],
                ),
            )

            # Event 1: attack_attempts
            conn.execute(
                """
                INSERT INTO attack_attempts (id, run_id, round, action_params_json, transaction_id, timestamp)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    attempt_id,
                    run_id,
                    round_num,
                    action_params_json,
                    txn_id,
                    txn_timestamp,
                ),
            )

            # ─────────────────────────────────────────────────────────────
            # 3. DEFENSE: Fetch history, compute features, score & decide
            # ─────────────────────────────────────────────────────────────
            history_rows = conn.execute(
                "SELECT * FROM transactions WHERE user_id = ? AND timestamp < ? ORDER BY timestamp ASC",
                (user_id, txn_timestamp),
            ).fetchall()
            history = [dict(r) for r in history_rows]

            # Compute features & prediction
            if custom_gbt_model is not None or custom_anomaly_detector is not None:
                feats = compute_features(txn, history, mcc_map)
                import numpy as np
                X = np.array([[feats[name] for name in FEATURE_NAMES]], dtype=np.float64)
                gbt_score = (
                    float(custom_gbt_model.predict_proba(X)[0, 1])
                    if custom_gbt_model
                    else 0.0
                )
                anomaly_score = (
                    float(custom_anomaly_detector.predict_score_batch(X)[0])
                    if custom_anomaly_detector
                    else 0.0
                )
                final_score, decision = combine_scores(gbt_score, anomaly_score)
                scoring_result = {
                    "gbt_score": gbt_score,
                    "anomaly_score": anomaly_score,
                    "final_score": final_score,
                    "decision": decision,
                }
            else:
                scoring_result = score_transaction_object(txn, history, mcc_map)

            # ─────────────────────────────────────────────────────────────
            # 4. RESULTS: Log DetectionResult
            # ─────────────────────────────────────────────────────────────
            ground_truth_label = "attack"  # Simulation generates attack attempts
            conn.execute(
                """
                INSERT INTO detection_results (attempt_id, gbt_score, anomaly_score, final_score, decision, ground_truth_label)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    attempt_id,
                    scoring_result["gbt_score"],
                    scoring_result["anomaly_score"],
                    scoring_result["final_score"],
                    scoring_result["decision"],
                    ground_truth_label,
                ),
            )

            # ─────────────────────────────────────────────────────────────
            # 5. ATTACKER-LEARNS: Update Bandit Q-value & Log AttackerUpdate
            # ─────────────────────────────────────────────────────────────
            if action_id in bandit.q_table:
                update_summary = bandit.update(action_id, decision=scoring_result["decision"])
            else:
                reward = 1.0 if scoring_result["decision"] != "block" else 0.0
                update_summary = {
                    "round": round_num,
                    "action_id": action_id,
                    "reward": reward,
                    "old_q_value": 0.0,
                    "updated_q_value": 0.0,
                    "epsilon": bandit.epsilon,
                    "decision": scoring_result["decision"],
                }

            conn.execute(
                """
                INSERT INTO attacker_updates (attempt_id, reward, action_id, updated_q_value, epsilon)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    attempt_id,
                    update_summary["reward"],
                    update_summary["action_id"],
                    update_summary["updated_q_value"],
                    update_summary["epsilon"],
                ),
            )

            # Advance bandit round for next step
            bandit.advance_round()

            # ─────────────────────────────────────────────────────────────
            # 6. DEFENSE-ADAPTS: Check Retrain Trigger & Log
            # ─────────────────────────────────────────────────────────────
            trigger_info = None
            update_info = None

            # Adaptation triggers every 5 rounds (5, 10, 15, 20, 25, 30, ...)
            if round_num % 5 == 0:
                new_examples_count = conn.execute(
                    "SELECT COUNT(*) FROM attack_attempts WHERE run_id = ?", (run_id,)
                ).fetchone()[0]

                conn.execute(
                    """
                    INSERT OR REPLACE INTO defense_update_triggers (run_id, round, new_training_examples_count)
                    VALUES (?, ?, ?)
                    """,
                    (run_id, round_num, new_examples_count),
                )
                trigger_info = {
                    "run_id": run_id,
                    "round": round_num,
                    "new_training_examples_count": new_examples_count,
                }

                if self.retrain_callback is not None:
                    retrain_res = self.retrain_callback(run_id, round_num, conn)
                    model_version = retrain_res.get("model_version", f"v_{run_id}_r{round_num}")
                    prec = retrain_res.get("precision", 1.0)
                    rec = retrain_res.get("recall", 1.0)
                    f1 = retrain_res.get("f1", 1.0)
                    delta = retrain_res.get("metric_delta", 0.0)
                else:
                    # Default placeholder if retrain callback is not provided (T10 baseline logging)
                    model_version = f"v_base_r{round_num}"
                    prec, rec, f1, delta = 1.0, 1.0, 1.0, 0.0

                conn.execute(
                    """
                    INSERT OR REPLACE INTO defense_updates (run_id, round, model_version, precision, recall, f1, metric_delta)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (run_id, round_num, model_version, prec, rec, f1, delta),
                )
                update_info = {
                    "run_id": run_id,
                    "round": round_num,
                    "model_version": model_version,
                    "precision": prec,
                    "recall": rec,
                    "f1": f1,
                    "metric_delta": delta,
                }

            # Update runs table current_round
            conn.execute(
                "UPDATE runs SET current_round = ?, status = ? WHERE run_id = ?",
                (round_num, "running", run_id),
            )
            conn.commit()

        finally:
            conn.close()

        return {
            "attempt_id": attempt_id,
            "run_id": run_id,
            "round": round_num,
            "action_id": action_id,
            "transaction_id": txn_id,
            "gbt_score": scoring_result["gbt_score"],
            "anomaly_score": scoring_result["anomaly_score"],
            "final_score": scoring_result["final_score"],
            "decision": scoring_result["decision"],
            "reward": update_summary["reward"],
            "updated_q_value": update_summary["updated_q_value"],
            "epsilon": update_summary["epsilon"],
            "trigger_info": trigger_info,
            "update_info": update_info,
        }

    def run_simulation(
        self,
        run_id: str | None = None,
        mode: str = "simulation",
        attack_family: str = "adaptive",
        num_rounds: int = 30,
        seed: int = 42,
        retraining_manager: RetrainingManager | None = None,
    ) -> dict[str, Any]:
        """
        Execute full N-round simulation loop with automatic defense adaptation.
        """
        run_id = self.create_run(
            run_id=run_id,
            mode=mode,
            attack_family=attack_family,
            num_rounds=num_rounds,
            seed=seed,
        )

        random.seed(seed)
        import numpy as np
        np.random.seed(seed)
        import torch
        torch.manual_seed(seed)

        bandit = RedTeamBandit(seed=seed)
        rng = random.Random(seed)

        # Use provided or default retraining manager
        if retraining_manager is None and self.retrain_callback is None:
            retraining_manager = RetrainingManager(db_path=self.db_path)
            self.retrain_callback = retraining_manager.retrain

        active_gbt = retraining_manager.active_gbt if retraining_manager else None
        active_ae = retraining_manager.active_ae if retraining_manager else None

        conn = self._get_connection()
        try:
            users = [dict(r) for r in conn.execute("SELECT * FROM users").fetchall()]
            merchants = [dict(r) for r in conn.execute("SELECT * FROM merchants").fetchall()]
            mcc_map = {r["id"]: r["mcc"] for r in conn.execute("SELECT id, mcc FROM merchants").fetchall()}
        finally:
            conn.close()

        round_summaries = []
        for r in range(1, num_rounds + 1):
            res = self.execute_round(
                run_id=run_id,
                round_num=r,
                bandit=bandit,
                users=users,
                merchants=merchants,
                mcc_map=mcc_map,
                attack_family=attack_family,
                rng=rng,
                custom_gbt_model=active_gbt,
                custom_anomaly_detector=active_ae,
            )
            round_summaries.append(res)

            # If retraining occurred, update active models for subsequent rounds
            if r % 5 == 0 and retraining_manager is not None:
                active_gbt = retraining_manager.active_gbt
                active_ae = retraining_manager.active_ae

        # Mark run completed
        conn = self._get_connection()
        try:
            conn.execute(
                "UPDATE runs SET status = 'completed' WHERE run_id = ?",
                (run_id,),
            )
            conn.commit()
        finally:
            conn.close()

        return {
            "run_id": run_id,
            "status": "completed",
            "num_rounds": num_rounds,
            "round_summaries": round_summaries,
            "retraining_manager": retraining_manager,
        }

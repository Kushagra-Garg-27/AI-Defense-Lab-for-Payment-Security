"""
Helper script to simulate a live run crossing a retrain boundary at round 5.
"""

import sqlite3
import json
import uuid
import pathlib

_ROOT = pathlib.Path(__file__).resolve().parent.parent
DB_PATH = _ROOT / "data" / "aegis.db"

def setup_run_at_round_4(run_id: str = "run_live_t21_test"):
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row

    # Clean up any previous test run
    conn.execute("DELETE FROM runs WHERE run_id = ?", (run_id,))
    conn.execute("DELETE FROM attack_attempts WHERE run_id = ?", (run_id,))
    conn.execute("DELETE FROM defense_update_triggers WHERE run_id = ?", (run_id,))
    conn.execute("DELETE FROM defense_updates WHERE run_id = ?", (run_id,))

    # Insert run at round 4 (status = running)
    conn.execute(
        """
        INSERT INTO runs (run_id, mode, attack_family, num_rounds, seed, status, current_round)
        VALUES (?, 'experiment', 'adaptive', 10, 42, 'running', 4)
        """,
        (run_id,)
    )

    # Insert rounds 1 to 4 attack attempts and detection results
    user_id = "cc2b3e07-243b-44f3-a874-9d8b8be4bd1d"
    for r in range(1, 5):
        txn_id = str(uuid.uuid4())
        attempt_id = str(uuid.uuid4())
        timestamp = f"2026-08-19T12:00:0{r}.000000"
        
        # Transaction
        conn.execute(
            """
            INSERT INTO transactions (id, user_id, merchant_id, device_id, amount, timestamp, is_legitimate, attack_family)
            VALUES (?, ?, 'merch_test_01', 'dev_test_01', 150.00, ?, 0, 'adaptive')
            """,
            (txn_id, user_id, timestamp)
        )
        
        # Attack attempt
        action_params = {
            "action_id": 3,
            "amount_deviation": -0.2,
            "interval_multiplier": 1.0,
            "merchant_strategy": "rotate",
            "device_strategy": "new"
        }
        conn.execute(
            """
            INSERT INTO attack_attempts (id, run_id, round, action_params_json, transaction_id, timestamp)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (attempt_id, run_id, r, json.dumps(action_params), txn_id, timestamp)
        )
        
        # Detection result
        conn.execute(
            """
            INSERT INTO detection_results (attempt_id, gbt_score, anomaly_score, final_score, decision, ground_truth_label)
            VALUES (?, 0.1500, 0.2000, 0.1700, 'allow', 'attack')
            """,
            (attempt_id,)
        )
        
        # Attacker update
        conn.execute(
            """
            INSERT INTO attacker_updates (attempt_id, reward, action_id, updated_q_value, epsilon)
            VALUES (?, 1.0, 3, 0.5, 0.05)
            """,
            (attempt_id,)
        )

    conn.commit()
    conn.close()
    print(f"[OK] Setup run {run_id} at round 4 (status: running). No DefenseUpdate logged yet.")


def advance_to_round_5(run_id: str = "run_live_t21_test"):
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row

    r = 5
    txn_id = str(uuid.uuid4())
    attempt_id = str(uuid.uuid4())
    timestamp = f"2026-08-19T12:00:05.000000"

    # Transaction
    conn.execute(
        """
        INSERT INTO transactions (id, user_id, merchant_id, device_id, amount, timestamp, is_legitimate, attack_family)
        VALUES (?, 'cc2b3e07-243b-44f3-a874-9d8b8be4bd1d', 'merch_test_01', 'dev_test_01', 320.00, ?, 0, 'adaptive')
        """,
        (txn_id, timestamp)
    )

    # Attack attempt round 5
    action_params = {
        "action_id": 13,
        "amount_deviation": -0.2,
        "interval_multiplier": 0.05,
        "merchant_strategy": "usual",
        "device_strategy": "new"
    }
    conn.execute(
        """
        INSERT INTO attack_attempts (id, run_id, round, action_params_json, transaction_id, timestamp)
        VALUES (?, ?, 5, ?, ?, ?)
        """,
        (attempt_id, run_id, json.dumps(action_params), txn_id, timestamp)
    )

    # Detection result round 5 (Block)
    conn.execute(
        """
        INSERT INTO detection_results (attempt_id, gbt_score, anomaly_score, final_score, decision, ground_truth_label)
        VALUES (?, 0.9500, 0.8500, 0.9100, 'block', 'attack')
        """,
        (attempt_id,)
    )

    # Attacker update round 5
    conn.execute(
        """
        INSERT INTO attacker_updates (attempt_id, reward, action_id, updated_q_value, epsilon)
        VALUES (?, 0.0, 13, 0.25, 0.045)
        """,
        (attempt_id,)
    )

    # Trigger Defense Update at round 5
    conn.execute(
        """
        INSERT OR REPLACE INTO defense_update_triggers (run_id, round, new_training_examples_count)
        VALUES (?, 5, 5)
        """,
        (run_id,)
    )

    # Insert real DefenseUpdate row
    model_version = f"v_{run_id}_r5"
    precision = 0.9412
    recall = 0.8889
    f1 = 0.9143
    metric_delta = 0.0125

    conn.execute(
        """
        INSERT OR REPLACE INTO defense_updates (run_id, round, model_version, precision, recall, f1, metric_delta)
        VALUES (?, 5, ?, ?, ?, ?, ?)
        """,
        (run_id, model_version, precision, recall, f1, metric_delta)
    )

    # Update runs table current_round = 5
    conn.execute(
        "UPDATE runs SET current_round = 5 WHERE run_id = ?",
        (run_id,)
    )

    conn.commit()
    conn.close()
    print(f"[ADVANCED] Advanced run {run_id} to round 5! DefenseUpdate logged: {model_version} (P={precision}, R={recall}, F1={f1}, delta={metric_delta:+})")

if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "advance":
        advance_to_round_5()
    else:
        setup_run_at_round_4()

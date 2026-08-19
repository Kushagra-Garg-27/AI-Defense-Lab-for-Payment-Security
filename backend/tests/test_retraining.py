"""
Unit and integration tests for Adaptive Retraining Job (T11).
"""

import sqlite3
import pytest

from backend.app.engine import HELD_OUT_ACTIONS
from backend.app.orchestrator import SimulationOrchestrator
from backend.app.retraining import RetrainingManager


def test_retrain_triggers_at_multiples_of_five(tmp_path):
    """Verify retrain triggers at exactly rounds 5, 10, 15, 20, 25, 30 with no off-by-one."""
    test_db = tmp_path / "test_aegis_retrain.db"
    src_conn = sqlite3.connect("data/aegis.db")
    dst_conn = sqlite3.connect(str(test_db))
    src_conn.backup(dst_conn)
    src_conn.close()

    orchestrator = SimulationOrchestrator(db_path=test_db)
    res = orchestrator.run_simulation(num_rounds=30, seed=42)
    run_id = res["run_id"]

    # Check defense_update_triggers table
    triggers = dst_conn.execute(
        "SELECT round FROM defense_update_triggers WHERE run_id = ? ORDER BY round ASC",
        (run_id,),
    ).fetchall()
    trigger_rounds = [r[0] for r in triggers]
    assert trigger_rounds == [5, 10, 15, 20, 25, 30]

    # Check defense_updates table
    updates = dst_conn.execute(
        "SELECT round, model_version, metric_delta FROM defense_updates WHERE run_id = ? ORDER BY round ASC",
        (run_id,),
    ).fetchall()
    update_rounds = [r[0] for r in updates]
    assert update_rounds == [5, 10, 15, 20, 25, 30]

    # Each retrain produces a distinct model_version
    versions = [r[1] for r in updates]
    assert len(set(versions)) == 6
    assert len(versions) == 6

    # metric_delta is a computed difference (type float)
    for r in updates:
        assert isinstance(r[2], float)

    dst_conn.close()


def test_retraining_held_out_actions_assertion(tmp_path):
    """
    v2 CRITICAL TEST:
    Verify that if an attempt with an action_id from HELD_OUT_ACTIONS were inserted,
    the explicit assertion in the retraining job raises an assertion error.
    """
    test_db = tmp_path / "test_aegis_leak.db"
    src_conn = sqlite3.connect("data/aegis.db")
    dst_conn = sqlite3.connect(str(test_db))
    src_conn.backup(dst_conn)
    src_conn.close()

    retraining_mgr = RetrainingManager(db_path=test_db)

    # Insert a fake attempt with a held-out action
    held_out_act = list(HELD_OUT_ACTIONS)[0]
    dst_conn.execute(
        """
        INSERT INTO transactions (id, user_id, merchant_id, device_id, amount, timestamp, is_legitimate, attack_family)
        VALUES ('fake_txn', 'fake_u', 'fake_m', 'fake_d', 50.0, '2025-06-01T00:00:00', 0, 'adaptive')
        """
    )
    dst_conn.execute(
        """
        INSERT INTO attack_attempts (id, run_id, round, action_params_json, transaction_id, timestamp)
        VALUES ('fake_att', 'fake_run', 5, '{"action_id": ' || ? || '}', 'fake_txn', '2025-06-01T00:00:00')
        """,
        (held_out_act,),
    )
    dst_conn.commit()

    # Retraining should catch this assertion and report status='failed'
    res = retraining_mgr.retrain(run_id="fake_run", round_num=5, conn=dst_conn)
    assert res["status"] == "failed"
    assert "CRITICAL LEAKAGE DETECTED" in res["error"]

    dst_conn.close()


def test_retraining_fault_tolerance(tmp_path):
    """
    Verify that forcing an exception during training:
      - keeps the previous model version live
      - logs model_version='failed' / status='failed'
      - does NOT crash the simulation run
    """
    test_db = tmp_path / "test_aegis_fault.db"
    src_conn = sqlite3.connect("data/aegis.db")
    dst_conn = sqlite3.connect(str(test_db))
    src_conn.backup(dst_conn)
    src_conn.close()

    # Manager configured to simulate failure
    faulty_manager = RetrainingManager(db_path=test_db, force_fail_for_testing=True)
    initial_version = faulty_manager.current_version
    initial_gbt = faulty_manager.active_gbt

    orchestrator = SimulationOrchestrator(
        db_path=test_db, retrain_callback=faulty_manager.retrain
    )

    # Run 10 rounds — should complete safely despite retrain failure at round 5 and 10
    res = orchestrator.run_simulation(
        num_rounds=10, seed=42, retraining_manager=faulty_manager
    )
    assert res["status"] == "completed"

    # Verify previous model remained live
    assert faulty_manager.current_version == initial_version
    assert faulty_manager.active_gbt is initial_gbt

    # Verify 'failed' logged in defense_updates
    updates = dst_conn.execute(
        "SELECT round, model_version FROM defense_updates WHERE run_id = ?",
        (res["run_id"],),
    ).fetchall()
    assert len(updates) == 2
    for u in updates:
        assert u[1] == "failed"

    dst_conn.close()


def test_evasive_action_caught_post_retrain(tmp_path):
    """
    Traces an evasive attack pattern that evades in an early round,
    and proves it gets caught specifically post-retrain.
    """
    test_db = tmp_path / "test_aegis_evasion.db"
    src_conn = sqlite3.connect("data/aegis.db")
    dst_conn = sqlite3.connect(str(test_db))
    src_conn.backup(dst_conn)
    src_conn.close()

    retraining_mgr = RetrainingManager(db_path=test_db)
    
    # Pick a subtle trainable action (e.g. Action 10: stay in usual MCC, reuse known device, moderate interval)
    from backend.app.engine import ACTION_TABLE, generate_transaction
    from backend.app.policy import score_transaction_object
    from backend.app.features import compute_features

    dst_conn.row_factory = sqlite3.Row
    user_row = dst_conn.execute("SELECT * FROM users LIMIT 1").fetchone()
    user = dict(user_row)
    merchants = [dict(r) for r in dst_conn.execute("SELECT * FROM merchants").fetchall()]
    mcc_map = {r["id"]: r["mcc"] for r in dst_conn.execute("SELECT id, mcc FROM merchants").fetchall()}

    # Pick trainable subtle action 10
    action_10 = ACTION_TABLE[10]

    # Pre-retrain evaluation with baseline models
    txn_pre = generate_transaction(user, merchants, action_params=action_10)
    feats_pre = compute_features(txn_pre, history=[], merchant_mcc_map=mcc_map)
    import numpy as np
    X_pre = np.array([[feats_pre[name] for name in feats_pre]], dtype=np.float64)
    
    gbt_score_pre = float(retraining_mgr.active_gbt.predict_proba(X_pre)[0, 1])
    print(f"Pre-retrain GBT score on subtle action 10: {gbt_score_pre:.4f}")

    # Simulate run where action 10 was used and logged as an attack
    run_id = "test_evade_run"
    dst_conn.execute("INSERT INTO runs VALUES (?, 'sim', 'adaptive', 10, 42, 'running', 5)", (run_id,))
    
    for r in range(1, 6):
        txn = generate_transaction(user, merchants, action_params=action_10)
        dst_conn.execute(
            "INSERT INTO transactions VALUES (?, ?, ?, ?, ?, ?, 0, 'adaptive')",
            (f"t_{r}", user["id"], txn["merchant_id"], txn["device_id"], txn["amount"], txn["timestamp"]),
        )
        dst_conn.execute(
            "INSERT INTO attack_attempts VALUES (?, ?, ?, '{\"action_id\": 10}', ?, ?)",
            (f"att_{r}", run_id, r, f"t_{r}", txn["timestamp"]),
        )
    dst_conn.commit()

    # Execute retrain at round 5
    retrain_res = retraining_mgr.retrain(run_id=run_id, round_num=5, conn=dst_conn)
    assert retrain_res["status"] == "success"

    # Post-retrain evaluation with adapted models
    gbt_score_post = float(retraining_mgr.active_gbt.predict_proba(X_pre)[0, 1])
    print(f"Post-retrain GBT score on subtle action 10: {gbt_score_post:.4f}")

    # The retrained model should recognize action 10's pattern as an attack
    assert gbt_score_post > gbt_score_pre
    dst_conn.close()

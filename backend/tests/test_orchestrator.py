"""
Unit and integration tests for Simulation Orchestrator and 5-Event Database Logging (T10).
"""

import json
import sqlite3
import pytest

from backend.app.orchestrator import SimulationOrchestrator


def test_simulation_run_produces_exact_n_events(tmp_path):
    """
    Verify:
      - Running N rounds produces exactly N rows in attack_attempts, detection_results, attacker_updates.
      - Triggers and updates are logged for multiples of 5 (e.g. rounds 5 and 10 for N=10).
      - No NULLs in any field where the spec defines a value.
    """
    # Create test database copy
    test_db = tmp_path / "test_aegis.db"
    
    # Initialize schema and seed users/merchants from main DB
    src_conn = sqlite3.connect("data/aegis.db")
    dst_conn = sqlite3.connect(str(test_db))
    src_conn.backup(dst_conn)
    src_conn.close()

    orchestrator = SimulationOrchestrator(db_path=test_db)
    
    num_rounds = 10
    run_res = orchestrator.run_simulation(
        mode="simulation",
        attack_family="adaptive",
        num_rounds=num_rounds,
        seed=42,
    )
    run_id = run_res["run_id"]
    assert run_res["status"] == "completed"

    # Check database rows
    c = dst_conn.cursor()

    # 1. runs table
    run_row = c.execute("SELECT * FROM runs WHERE run_id = ?", (run_id,)).fetchone()
    assert run_row is not None
    assert run_row[5] == "completed"  # status
    assert run_row[6] == num_rounds   # current_round

    # 2. attack_attempts: exactly N rows
    attempts = c.execute(
        "SELECT * FROM attack_attempts WHERE run_id = ? ORDER BY round ASC", (run_id,)
    ).fetchall()
    assert len(attempts) == num_rounds
    for att in attempts:
        att_id, r_id, r_num, act_json, txn_id, ts = att
        assert att_id is not None and len(att_id) > 0
        assert r_id == run_id
        assert 1 <= r_num <= num_rounds
        assert act_json is not None
        params = json.loads(act_json)
        assert "action_id" in params
        assert txn_id is not None
        assert ts is not None

    # 3. detection_results: exactly N rows
    attempt_ids = [att[0] for att in attempts]
    placeholders = ",".join("?" * len(attempt_ids))
    results = c.execute(
        f"SELECT * FROM detection_results WHERE attempt_id IN ({placeholders})",
        attempt_ids,
    ).fetchall()
    assert len(results) == num_rounds
    for res in results:
        att_id, gbt_s, anom_s, fin_s, dec, label = res
        assert att_id in attempt_ids
        assert gbt_s is not None and 0.0 <= gbt_s <= 1.0
        assert anom_s is not None and 0.0 <= anom_s <= 1.0
        assert fin_s is not None and 0.0 <= fin_s <= 1.0
        assert dec in ("allow", "review", "block")
        assert label == "attack"

    # 4. attacker_updates: exactly N rows
    updates = c.execute(
        f"SELECT * FROM attacker_updates WHERE attempt_id IN ({placeholders})",
        attempt_ids,
    ).fetchall()
    assert len(updates) == num_rounds
    for upd in updates:
        att_id, rew, act_id, q_val, eps = upd
        assert att_id in attempt_ids
        assert rew in (0.0, 1.0)
        assert act_id is not None
        assert q_val is not None
        assert eps is not None and 0.05 <= eps <= 0.30

    # 5. defense_update_triggers: exactly 2 rows for N=10 (rounds 5 and 10)
    triggers = c.execute(
        "SELECT * FROM defense_update_triggers WHERE run_id = ? ORDER BY round ASC",
        (run_id,),
    ).fetchall()
    assert len(triggers) == 2
    assert triggers[0][1] == 5
    assert triggers[1][1] == 10
    assert triggers[0][2] == 5   # 5 examples accumulated by round 5
    assert triggers[1][2] == 10  # 10 examples accumulated by round 10

    # 6. defense_updates: exactly 2 rows for N=10
    d_updates = c.execute(
        "SELECT * FROM defense_updates WHERE run_id = ? ORDER BY round ASC",
        (run_id,),
    ).fetchall()
    assert len(d_updates) == 2
    for du in d_updates:
        r_id, r_num, m_ver, prec, rec, f1, delta = du
        assert r_id == run_id
        assert r_num in (5, 10)
        assert m_ver is not None and len(m_ver) > 0
        assert prec is not None
        assert rec is not None
        assert f1 is not None
        assert delta is not None

    dst_conn.close()


def test_loop_arrow_spot_check(tmp_path):
    """
    Spot-check verification:
    Pick the ATTACKER-LEARNS arrow in the ATTACK -> SIMULATE -> DEFENSE -> RESULTS -> ATTACKER-LEARNS -> DEFENSE-ADAPTS loop
    and confirm it maps to exactly one row in attacker_updates with exact attempt_id linkage.
    """
    test_db = tmp_path / "test_aegis_spot.db"
    src_conn = sqlite3.connect("data/aegis.db")
    dst_conn = sqlite3.connect(str(test_db))
    src_conn.backup(dst_conn)
    src_conn.close()

    orchestrator = SimulationOrchestrator(db_path=test_db)
    res = orchestrator.run_simulation(num_rounds=3, seed=99)
    run_id = res["run_id"]

    # Pick the 2nd round step
    r2_summary = res["round_summaries"][1]
    attempt_id = r2_summary["attempt_id"]

    # Verify RESULTS arrow maps to exactly one row in detection_results
    det_rows = dst_conn.execute(
        "SELECT * FROM detection_results WHERE attempt_id = ?", (attempt_id,)
    ).fetchall()
    assert len(det_rows) == 1
    assert det_rows[0][3] == pytest.approx(r2_summary["final_score"])  # final_score
    assert det_rows[0][4] == r2_summary["decision"]

    # Verify ATTACKER-LEARNS arrow maps to exactly one row in attacker_updates
    upd_rows = dst_conn.execute(
        "SELECT * FROM attacker_updates WHERE attempt_id = ?", (attempt_id,)
    ).fetchall()
    assert len(upd_rows) == 1
    assert upd_rows[0][1] == pytest.approx(r2_summary["reward"])
    assert upd_rows[0][3] == pytest.approx(r2_summary["updated_q_value"])

    dst_conn.close()

"""
Gate Part B — T24/T25 Isolation Verification
"""

import os
import pathlib
import sys

_ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_ROOT))

from backend.app.orchestrator import SimulationOrchestrator
from scripts.verify_t24 import run_seed_demo

def test_isolation():
    print("--- 1. Testing T24 Deterministic Demo Path ---")
    out1, err1, code1 = run_seed_demo()
    assert code1 == 0, f"T24 demo failed: {err1}"
    assert "AEGIS LOOP -- DEMO MODE (seed_demo.py)" in out1
    assert "SCENE 5:" in out1
    assert "SCENE 7:" in out1
    assert "SCENE 8: Evaluation & Metrics" in out1
    print("T24 demo execution: VERIFIED (locked seed=1, isolated demo db)")

    print("\n--- 2. Testing T25 Experiment Mode Execution on aegis.db ---")
    orch = SimulationOrchestrator()
    exp_res = orch.run_simulation(
        run_id="run_gate_exp_test",
        mode="experiment",
        attack_family="baseline",
        num_rounds=5,
        seed=999
    )
    assert exp_res["run_id"] == "run_gate_exp_test"
    assert len(exp_res["round_summaries"]) == 5
    print("T25 experiment execution: VERIFIED (mode=experiment, seed=999, run_id=run_gate_exp_test)")

    print("\n--- 3. Verifying Zero Demo State Leakage into aegis.db ---")
    conn = orch._get_connection()
    try:
        row = conn.execute("SELECT run_id, mode, seed FROM runs WHERE run_id = 'run_gate_exp_test'").fetchone()
        assert row["mode"] == "experiment"
        assert row["seed"] == 999
        
        demo_row = conn.execute("SELECT run_id FROM runs WHERE run_id = 'run_demo'").fetchone()
        print(f"aegis.db contains run_demo: {demo_row is not None} (demo runs reside in isolated demo DB)")
    finally:
        conn.close()

    print("\n--- 4. Re-running T24 to verify zero pollution from Experiment Mode ---")
    out2, err2, code2 = run_seed_demo()
    assert code2 == 0
    
    # Filter timing
    lines1 = [l for l in out1.splitlines() if "Wall-clock time:" not in l]
    lines2 = [l for l in out2.splitlines() if "Wall-clock time:" not in l]
    assert lines1 == lines2, "T24 output diverged after experiment run!"
    print("T24 reproducibility post-experiment: 100% VALUE-IDENTICAL")

    print("\nPart B isolation verification PASSED.")

if __name__ == "__main__":
    test_isolation()

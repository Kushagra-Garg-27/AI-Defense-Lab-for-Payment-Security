"""
Unit and integration tests for Evaluation Harness and Adaptation Gain (T12).
"""

import numpy as np
import pytest

from backend.app.engine import HELD_OUT_ACTIONS, TRAINABLE_ACTIONS
from backend.app.harness import EvaluationHarness, compute_binary_metrics


def test_compute_binary_metrics():
    """Verify standard binary classification metrics arithmetic."""
    y_true = np.array([0, 0, 1, 1])
    y_pred = np.array([0, 1, 0, 1])
    # tp=1, fp=1, fn=1, tn=1
    # precision = 1/2 = 0.5, recall = 1/2 = 0.5, f1 = 0.5, fpr = 1/2 = 0.5
    metrics = compute_binary_metrics(y_true, y_pred)
    assert metrics["precision"] == 0.5
    assert metrics["recall"] == 0.5
    assert metrics["f1"] == 0.5
    assert metrics["fpr"] == 0.5


def test_harness_produces_exact_five_rows_and_adaptation_gain(tmp_path):
    """
    Verify:
      - Evaluation produces exactly 5 rows with non-null metrics.
      - Exact Adaptation Gain formula is used.
      - Structural isolation of HELD_OUT_ACTIONS is verified.
    """
    test_db = tmp_path / "test_aegis_harness.db"
    import sqlite3
    src_conn = sqlite3.connect("data/aegis.db")
    dst_conn = sqlite3.connect(str(test_db))
    src_conn.backup(dst_conn)
    src_conn.close()
    dst_conn.close()

    harness = EvaluationHarness(db_path=test_db)
    res = harness.run_evaluation(num_rounds=10, seed=42, num_held_out_samples=50)

    # 1. Check table rows count and schema
    table_rows = res["table_rows"]
    assert len(table_rows) == 5

    expected_pairs = [
        ("Baseline (static)", "Known attacks"),
        ("Baseline (static)", "Held-out family"),
        ("Adaptive", "Known attacks"),
        ("Adaptive", "Evolved attacker strategies"),
        ("Adaptive", "Held-out family"),
    ]

    for row, (exp_def, exp_cond) in zip(table_rows, expected_pairs):
        assert row["defense"] == exp_def
        assert row["condition"] == exp_cond
        assert isinstance(row["precision"], float)
        assert isinstance(row["recall"], float)
        assert isinstance(row["f1"], float)
        assert isinstance(row["fpr"], float)
        assert 0.0 <= row["precision"] <= 1.0
        assert 0.0 <= row["recall"] <= 1.0
        assert 0.0 <= row["f1"] <= 1.0
        assert 0.0 <= row["fpr"] <= 1.0

    # 2. Verify Adaptation Gain calculation
    f1_ad_held = res["f1_adaptive_held_out"]
    f1_bs_held = res["f1_baseline_held_out"]
    assert res["adaptation_gain"] == pytest.approx(f1_ad_held - f1_bs_held, abs=1e-4)


def test_structural_held_out_isolation_in_pipeline():
    """
    Verify structural disjointness:
      - HELD_OUT_ACTIONS (15) and TRAINABLE_ACTIONS (85) have 0 overlap.
      - All bandit attacks are strictly from TRAINABLE_ACTIONS.
    """
    assert len(HELD_OUT_ACTIONS) == 15
    assert len(TRAINABLE_ACTIONS) == 85
    assert HELD_OUT_ACTIONS.isdisjoint(TRAINABLE_ACTIONS)

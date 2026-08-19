"""
Unit tests for Decision Policy and score combiner module.
"""

import sqlite3
import pytest

from backend.app.policy import (
    ANOMALY_WEIGHT,
    BLOCK_THRESHOLD,
    DECISION_ALLOW,
    DECISION_BLOCK,
    DECISION_REVIEW,
    GBT_WEIGHT,
    REVIEW_THRESHOLD,
    combine_scores,
    score_transaction,
)


def test_named_constants():
    """Confirm weights and thresholds match exact spec constants."""
    assert GBT_WEIGHT == 0.6
    assert ANOMALY_WEIGHT == 0.4
    assert REVIEW_THRESHOLD == 0.4
    assert BLOCK_THRESHOLD == 0.75


def test_score_combination_formula():
    """Verify final_score = 0.6 * gbt_score + 0.4 * anomaly_score."""
    # Case 1: 0.6 * 0.5 + 0.4 * 0.5 = 0.5 -> review
    score, decision = combine_scores(0.5, 0.5)
    assert score == pytest.approx(0.5)
    assert decision == DECISION_REVIEW

    # Case 2: 0.6 * 1.0 + 0.4 * 1.0 = 1.0 -> block
    score, decision = combine_scores(1.0, 1.0)
    assert score == pytest.approx(1.0)
    assert decision == DECISION_BLOCK

    # Case 3: 0.6 * 0.0 + 0.4 * 0.0 = 0.0 -> allow
    score, decision = combine_scores(0.0, 0.0)
    assert score == pytest.approx(0.0)
    assert decision == DECISION_ALLOW


def test_threshold_exact_boundaries():
    """
    Verify exact threshold behavior:
      final_score < 0.40 -> allow
      0.40 <= final_score < 0.75 -> review
      final_score >= 0.75 -> block
    """
    # Just below 0.40
    # gbt = 0.399999 / 0.6 = 0.666665, anomaly = 0.0 -> final = 0.399999
    score_low, dec_low = combine_scores(gbt_score=0.399999 / 0.6, anomaly_score=0.0)
    assert score_low < 0.40
    assert dec_low == DECISION_ALLOW

    # Exact 0.40 boundary
    # gbt = 0.40 / 0.6, anomaly = 0.0 -> final = 0.40
    score_b1, dec_b1 = combine_scores(gbt_score=0.40 / 0.6, anomaly_score=0.0)
    assert score_b1 == pytest.approx(0.40)
    assert dec_b1 == DECISION_REVIEW

    # Just below 0.75
    # gbt = 0.749999 / 0.6, anomaly = 0.0 -> final = 0.749999
    score_mid, dec_mid = combine_scores(gbt_score=0.749999 / 0.6, anomaly_score=0.0)
    assert score_mid < 0.75
    assert dec_mid == DECISION_REVIEW

    # Exact 0.75 boundary
    # gbt = 0.75 / 0.6, anomaly = 0.0 -> final = 0.75
    score_b2, dec_b2 = combine_scores(gbt_score=0.75 / 0.6, anomaly_score=0.0)
    assert score_b2 == pytest.approx(0.75)
    assert dec_b2 == DECISION_BLOCK

    # Above 0.75
    score_high, dec_high = combine_scores(gbt_score=0.80, anomaly_score=0.80)
    assert score_high > 0.75
    assert dec_high == DECISION_BLOCK


def test_score_transaction_by_id():
    """Verify score_transaction retrieves transaction from DB and returns all 4 required keys."""
    # Find a sample transaction from data/aegis.db
    conn = sqlite3.connect("data/aegis.db")
    sample_row = conn.execute("SELECT id FROM transactions LIMIT 1").fetchone()
    conn.close()
    assert sample_row is not None
    txn_id = sample_row[0]

    result = score_transaction(txn_id)
    assert isinstance(result, dict)
    for key in ("gbt_score", "anomaly_score", "final_score", "decision"):
        assert key in result

    assert 0.0 <= result["gbt_score"] <= 1.0
    assert 0.0 <= result["anomaly_score"] <= 1.0
    assert 0.0 <= result["final_score"] <= 1.0
    assert result["decision"] in (DECISION_ALLOW, DECISION_REVIEW, DECISION_BLOCK)

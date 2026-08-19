"""
Unit and integration tests for Baseline GBT model and temporal split pipeline.
"""

import numpy as np
import pytest

from backend.app.defense import predict_gbt_score, predict_gbt_score_batch
from backend.app.engine import BASELINE_ACTION_ID, HELD_OUT_ACTIONS, TRAINABLE_ACTIONS
from backend.app.features import FEATURE_NAMES
from scripts.train_baseline_gbt import build_feature_matrix


def test_baseline_action_isolation():
    """Verify that baseline attack action is strictly in TRAINABLE_ACTIONS and not HELD_OUT_ACTIONS."""
    assert BASELINE_ACTION_ID in TRAINABLE_ACTIONS
    assert BASELINE_ACTION_ID not in HELD_OUT_ACTIONS
    assert len(HELD_OUT_ACTIONS) == 15
    assert len(TRAINABLE_ACTIONS) == 85


def test_temporal_feature_matrix_isolation():
    """Verify that build_feature_matrix does not allow future leakage or cross-contamination."""
    mcc_map = {"M1": "5411", "M2": "4111"}
    txns = [
        {"id": "T1", "user_id": "U1", "merchant_id": "M1", "device_id": "D1", "amount": 10.0, "timestamp": "2025-01-01T00:00:00", "is_legitimate": 1, "attack_family": None},
        {"id": "T2", "user_id": "U1", "merchant_id": "M1", "device_id": "D1", "amount": 20.0, "timestamp": "2025-01-02T00:00:00", "is_legitimate": 1, "attack_family": None},
        {"id": "T3", "user_id": "U1", "merchant_id": "M2", "device_id": "D2", "amount": 500.0, "timestamp": "2025-01-03T00:00:00", "is_legitimate": 0, "attack_family": "baseline"},
    ]

    train_txns = txns[:2]
    val_txns = txns[2:]

    # Train feature matrix
    X_train, y_train, train_hist = build_feature_matrix(train_txns, mcc_map, initial_user_history=None)
    assert X_train.shape == (2, 6)
    assert list(y_train) == [0, 0]

    # Verify train_hist only has T1 and T2
    assert "U1" in train_hist
    assert [t["id"] for t in train_hist["U1"]] == ["T1", "T2"]

    # Val feature matrix built with train_hist
    X_val, y_val, val_hist = build_feature_matrix(val_txns, mcc_map, initial_user_history=train_hist)
    assert X_val.shape == (1, 6)
    assert list(y_val) == [1]

    # Val features for T3 should reflect T1, T2 history
    # device_seen_before for D2 should be 0.0 because history only has D1
    device_feat_idx = FEATURE_NAMES.index("device_seen_before")
    assert X_val[0, device_feat_idx] == 0.0


def test_inference_module():
    """Verify inference functions run without error and return expected output types/bounds."""
    # Test batch prediction
    dummy_features = np.zeros((3, 6), dtype=np.float64)
    scores = predict_gbt_score_batch(dummy_features)
    assert len(scores) == 3
    assert all(0.0 <= s <= 1.0 for s in scores)

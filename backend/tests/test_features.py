"""
Unit tests for backend.app.features.compute_features

Each test case uses HAND-COMPUTED expected values — the arithmetic is shown
step-by-step in comments so a reviewer can verify independently.
"""

import pytest

from backend.app.features import FEATURE_NAMES, compute_features


# ─── Helpers ────────────────────────────────────────────────────────────────

def _txn(
    txn_id: str,
    user_id: str,
    merchant_id: str,
    device_id: str,
    amount: float,
    timestamp: str,
) -> dict:
    """Shortcut to build a transaction dict matching the schema."""
    return {
        "id": txn_id,
        "user_id": user_id,
        "merchant_id": merchant_id,
        "device_id": device_id,
        "amount": amount,
        "timestamp": timestamp,
        "is_legitimate": 1,
        "attack_family": None,
    }


# ═══════════════════════════════════════════════════════════════════════════
# TEST 1 — First-ever transaction for a cardholder (no history)
# ═══════════════════════════════════════════════════════════════════════════
#
# Hand-computation:
#   history = [] (empty)
#   All features fall back to defaults:
#     amount_vs_median_ratio     = 1.0   (no prior amounts to compare)
#     time_delta_vs_median_cadence = 1.0 (no prior timestamps)
#     mcc_match_top5             = 0.0   (no history → no pattern)
#     device_seen_before         = 0.0   (no history → never seen)
#     rolling_24h_count          = 0.0
#     rolling_24h_amount         = 0.0

def test_no_history():
    target = _txn("T1", "U1", "M1", "D1", 50.0, "2025-01-01T12:00:00")
    mcc_map = {"M1": "5411"}

    features = compute_features(target, history=[], merchant_mcc_map=mcc_map)

    # Exactly 6 features, no more
    assert set(features.keys()) == set(FEATURE_NAMES)
    assert len(features) == 6

    assert features["amount_vs_median_ratio"] == 1.0
    assert features["time_delta_vs_median_cadence"] == 1.0
    assert features["mcc_match_top5"] == 0.0
    assert features["device_seen_before"] == 0.0
    assert features["rolling_24h_count"] == 0.0
    assert features["rolling_24h_amount"] == 0.0


# ═══════════════════════════════════════════════════════════════════════════
# TEST 2 — Clear anomaly: new device, unusual MCC, high amount, fast timing
# ═══════════════════════════════════════════════════════════════════════════
#
# History for user U1 (sorted by timestamp):
#   T1: amount=100, ts=2025-01-01T00:00, merchant=M1(5411), device=D1
#   T2: amount=200, ts=2025-01-01T06:00, merchant=M2(5411), device=D1
#   T3: amount=150, ts=2025-01-02T06:00, merchant=M3(4111), device=D1
#   T4: amount=50,  ts=2025-01-03T06:00, merchant=M4(5812), device=D2
#
# Target:
#   T5: amount=300, ts=2025-01-03T12:00, merchant=M5(5732), device=D3
#
# Hand-computation:
#
# 1. amount_vs_median_ratio:
#    Prior amounts sorted: [50, 100, 150, 200]
#    Median = (100 + 150) / 2 = 125.0
#    Ratio = 300 / 125 = 2.4
#
# 2. time_delta_vs_median_cadence:
#    Gap T4→T5 = 2025-01-03T12:00 − 2025-01-03T06:00 = 6 hours = 21600 sec
#    Prior gaps:
#      T1→T2 = 06:00−00:00 =  6 h = 21600 s
#      T2→T3 = 2025-01-02T06:00 − 2025-01-01T06:00 = 24 h = 86400 s
#      T3→T4 = 2025-01-03T06:00 − 2025-01-02T06:00 = 24 h = 86400 s
#    Sorted gaps: [21600, 86400, 86400]
#    Median = 86400
#    Ratio = 21600 / 86400 = 0.25
#
# 3. mcc_match_top5:
#    History MCCs: 5411(×2), 4111(×1), 5812(×1)
#    Top 5 = {5411, 4111, 5812}
#    T5 MCC = 5732 → NOT in top 5 → 0
#
# 4. device_seen_before:
#    History devices = {D1, D2};  T5 device = D3 → NOT seen → 0
#
# 5. rolling_24h_count:
#    Window: (2025-01-02T12:00, 2025-01-03T12:00]
#    T4 at 2025-01-03T06:00 → 6 h before → IN window  → count 1
#    T3 at 2025-01-02T06:00 → 30 h before → OUTSIDE    → stop
#    Count = 1
#
# 6. rolling_24h_amount:
#    T4 amount = 50 → sum = 50.0

def test_clear_anomaly():
    mcc_map = {
        "M1": "5411", "M2": "5411", "M3": "4111",
        "M4": "5812", "M5": "5732",
    }
    history = [
        _txn("T1", "U1", "M1", "D1", 100.0, "2025-01-01T00:00:00"),
        _txn("T2", "U1", "M2", "D1", 200.0, "2025-01-01T06:00:00"),
        _txn("T3", "U1", "M3", "D1", 150.0, "2025-01-02T06:00:00"),
        _txn("T4", "U1", "M4", "D2",  50.0, "2025-01-03T06:00:00"),
    ]
    target = _txn("T5", "U1", "M5", "D3", 300.0, "2025-01-03T12:00:00")

    features = compute_features(target, history, mcc_map)

    assert set(features.keys()) == set(FEATURE_NAMES)
    assert len(features) == 6

    assert features["amount_vs_median_ratio"] == pytest.approx(2.4)
    assert features["time_delta_vs_median_cadence"] == pytest.approx(0.25)
    assert features["mcc_match_top5"] == 0.0
    assert features["device_seen_before"] == 0.0
    assert features["rolling_24h_count"] == 1.0
    assert features["rolling_24h_amount"] == pytest.approx(50.0)


# ═══════════════════════════════════════════════════════════════════════════
# TEST 3 — Normal behaviour: same device, familiar MCC, typical amount
# ═══════════════════════════════════════════════════════════════════════════
#
# History for user U2 (sorted by timestamp):
#   H1: amount=100, ts=2025-03-01T08:00, merchant=MA(5411), device=DX
#   H2: amount=100, ts=2025-03-02T08:00, merchant=MA(5411), device=DX
#   H3: amount=100, ts=2025-03-03T08:00, merchant=MA(5411), device=DX
#
# Target:
#   T:  amount=100, ts=2025-03-03T20:00, merchant=MA(5411), device=DX
#
# Hand-computation:
#
# 1. amount_vs_median_ratio:
#    Prior amounts: [100, 100, 100]  →  median = 100
#    Ratio = 100 / 100 = 1.0
#
# 2. time_delta_vs_median_cadence:
#    Gap H3→T = 2025-03-03T20:00 − 2025-03-03T08:00 = 12 h = 43200 s
#    Prior gaps:
#      H1→H2 = 24 h = 86400 s
#      H2→H3 = 24 h = 86400 s
#    Median = 86400
#    Ratio = 43200 / 86400 = 0.5
#
# 3. mcc_match_top5:
#    History MCCs: 5411(×3)  →  top 5 = {5411}
#    T MCC = 5411 → IN top 5 → 1
#
# 4. device_seen_before:
#    History devices = {DX};  T device = DX → SEEN → 1
#
# 5. rolling_24h_count:
#    Window: (2025-03-02T20:00, 2025-03-03T20:00]
#    H3 at 2025-03-03T08:00 → 12 h before → IN window → count 1
#    H2 at 2025-03-02T08:00 → 36 h before → OUTSIDE → stop
#    Count = 1
#
# 6. rolling_24h_amount:
#    H3 amount = 100 → sum = 100.0

def test_normal_behaviour():
    mcc_map = {"MA": "5411"}
    history = [
        _txn("H1", "U2", "MA", "DX", 100.0, "2025-03-01T08:00:00"),
        _txn("H2", "U2", "MA", "DX", 100.0, "2025-03-02T08:00:00"),
        _txn("H3", "U2", "MA", "DX", 100.0, "2025-03-03T08:00:00"),
    ]
    target = _txn("T", "U2", "MA", "DX", 100.0, "2025-03-03T20:00:00")

    features = compute_features(target, history, mcc_map)

    assert set(features.keys()) == set(FEATURE_NAMES)
    assert len(features) == 6

    assert features["amount_vs_median_ratio"] == pytest.approx(1.0)
    assert features["time_delta_vs_median_cadence"] == pytest.approx(0.5)
    assert features["mcc_match_top5"] == 1.0
    assert features["device_seen_before"] == 1.0
    assert features["rolling_24h_count"] == 1.0
    assert features["rolling_24h_amount"] == pytest.approx(100.0)


# ═══════════════════════════════════════════════════════════════════════════
# TEST 4 (bonus) — Verify exactly 6 feature names, no extras
# ═══════════════════════════════════════════════════════════════════════════

def test_feature_count_and_names():
    assert len(FEATURE_NAMES) == 6
    assert FEATURE_NAMES == [
        "amount_vs_median_ratio",
        "time_delta_vs_median_cadence",
        "mcc_match_top5",
        "device_seen_before",
        "rolling_24h_count",
        "rolling_24h_amount",
    ]

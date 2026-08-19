"""
Aegis Loop — Feature Pipeline

Computes exactly 6 features per transaction from the transactions table
(rolling window over cardholder history).  No external enrichment — only
transaction records and a static merchant-MCC lookup are used.

Features
────────
  1. amount_vs_median_ratio        txn amount / median of cardholder's prior amounts
  2. time_delta_vs_median_cadence  gap since last txn / median of prior inter-txn gaps
  3. mcc_match_top5                1 if merchant MCC is in cardholder's top-5 historical MCCs
  4. device_seen_before            1 if device_id appeared in cardholder's prior txns
  5. rolling_24h_count             count of cardholder's txns in the preceding 24 hours
  6. rolling_24h_amount            sum of amounts of cardholder's txns in preceding 24 hours

Edge-case defaults (no prior history):
  amount_vs_median_ratio      → 1.0  (no baseline to compare against)
  time_delta_vs_median_cadence → 1.0  (no baseline to compare against)
  mcc_match_top5              → 0    (no history ⇒ no established pattern)
  device_seen_before          → 0    (no history ⇒ never seen)
  rolling_24h_count           → 0
  rolling_24h_amount          → 0.0
"""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timedelta
from statistics import median
from typing import Any

# The exact feature names produced — no more, no fewer.
FEATURE_NAMES: list[str] = [
    "amount_vs_median_ratio",
    "time_delta_vs_median_cadence",
    "mcc_match_top5",
    "device_seen_before",
    "rolling_24h_count",
    "rolling_24h_amount",
]


def _parse_ts(ts: str | datetime) -> datetime:
    """Parse an ISO-format timestamp string, or pass through a datetime."""
    if isinstance(ts, datetime):
        return ts
    return datetime.fromisoformat(ts)


def compute_features(
    txn: dict[str, Any],
    history: list[dict[str, Any]],
    merchant_mcc_map: dict[str, str],
) -> dict[str, float]:
    """
    Compute the 6 transaction-level features.

    Parameters
    ----------
    txn : dict
        The target transaction (keys: id, user_id, merchant_id, device_id,
        amount, timestamp, is_legitimate, attack_family).
    history : list[dict]
        Prior transactions for the *same* cardholder, sorted ascending by
        timestamp.  Must contain only rows from the ``transactions`` table.
    merchant_mcc_map : dict[str, str]
        Static lookup mapping merchant_id → MCC code.  Built once from the
        ``merchants`` table by the caller; the feature logic itself only
        analyses transaction data.

    Returns
    -------
    dict with exactly 6 float-valued features keyed by FEATURE_NAMES.
    """
    txn_amount: float = txn["amount"]
    txn_ts: datetime = _parse_ts(txn["timestamp"])
    txn_merchant_id: str = txn["merchant_id"]
    txn_device_id: str = txn["device_id"]

    # ------------------------------------------------------------------
    # Quick exit: no prior history → all defaults
    # ------------------------------------------------------------------
    if not history:
        return {
            "amount_vs_median_ratio": 1.0,
            "time_delta_vs_median_cadence": 1.0,
            "mcc_match_top5": 0.0,
            "device_seen_before": 0.0,
            "rolling_24h_count": 0.0,
            "rolling_24h_amount": 0.0,
        }

    # ------------------------------------------------------------------
    # Pre-parse history timestamps (assumed sorted ascending)
    # ------------------------------------------------------------------
    hist_amounts: list[float] = [h["amount"] for h in history]
    hist_timestamps: list[datetime] = [_parse_ts(h["timestamp"]) for h in history]
    hist_merchant_ids: list[str] = [h["merchant_id"] for h in history]
    hist_device_ids: set[str] = {h["device_id"] for h in history}

    # ------------------------------------------------------------------
    # Feature 1: amount_vs_median_ratio
    # ------------------------------------------------------------------
    median_amount: float = median(hist_amounts)
    if median_amount > 0:
        amount_vs_median_ratio = txn_amount / median_amount
    else:
        amount_vs_median_ratio = 1.0

    # ------------------------------------------------------------------
    # Feature 2: time_delta_vs_median_cadence
    # ------------------------------------------------------------------
    # Gap between the target txn and the most recent prior txn
    last_ts = hist_timestamps[-1]
    actual_gap = (txn_ts - last_ts).total_seconds()

    # Compute median of prior inter-transaction gaps
    if len(hist_timestamps) >= 2:
        prior_gaps = [
            (hist_timestamps[i + 1] - hist_timestamps[i]).total_seconds()
            for i in range(len(hist_timestamps) - 1)
        ]
        median_gap = median(prior_gaps)
    else:
        # Only 1 prior txn → no inter-txn gap baseline; use the actual gap
        # as the "expected" gap so the ratio defaults to 1.0
        median_gap = actual_gap

    if median_gap > 0:
        time_delta_vs_median_cadence = actual_gap / median_gap
    else:
        time_delta_vs_median_cadence = 1.0

    # ------------------------------------------------------------------
    # Feature 3: mcc_match_top5
    # ------------------------------------------------------------------
    hist_mccs = [merchant_mcc_map.get(mid, mid) for mid in hist_merchant_ids]
    mcc_counts = Counter(hist_mccs)
    # Top 5 MCCs by frequency (ties broken arbitrarily by Counter.most_common)
    top5_mccs = {mcc for mcc, _ in mcc_counts.most_common(5)}
    txn_mcc = merchant_mcc_map.get(txn_merchant_id, txn_merchant_id)
    mcc_match_top5 = 1.0 if txn_mcc in top5_mccs else 0.0

    # ------------------------------------------------------------------
    # Feature 4: device_seen_before
    # ------------------------------------------------------------------
    device_seen_before = 1.0 if txn_device_id in hist_device_ids else 0.0

    # ------------------------------------------------------------------
    # Feature 5 & 6: rolling 24h count and amount
    # ------------------------------------------------------------------
    window_start = txn_ts - timedelta(hours=24)
    rolling_24h_count = 0.0
    rolling_24h_amount = 0.0
    for i in range(len(hist_timestamps) - 1, -1, -1):
        if hist_timestamps[i] > window_start:
            rolling_24h_count += 1.0
            rolling_24h_amount += hist_amounts[i]
        else:
            # History is sorted ascending, so once we pass the window we
            # can stop early.
            break

    return {
        "amount_vs_median_ratio": amount_vs_median_ratio,
        "time_delta_vs_median_cadence": time_delta_vs_median_cadence,
        "mcc_match_top5": mcc_match_top5,
        "device_seen_before": device_seen_before,
        "rolling_24h_count": rolling_24h_count,
        "rolling_24h_amount": rolling_24h_amount,
    }

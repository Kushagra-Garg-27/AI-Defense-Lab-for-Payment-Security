"""
Aegis Loop — Transaction Mutation Engine

THE SINGLE SOURCE OF TRUTH for transaction generation.  Nothing else in the
codebase should create transaction dicts independently.

Provides:
  - ACTION_TABLE:       100 discrete action_params combos (index 0-99)
  - HELD_OUT_ACTIONS:   15 reserved indices (cardholder-mimicry profile)
  - TRAINABLE_ACTIONS:  85 indices available for live simulation
  - BASELINE_ACTION_ID: fixed extreme-end action for non-adaptive attacks
  - generate_transaction(): the single shared generator function
  - generate_baseline_attack(): convenience wrapper for baseline attacks
  - generate_legitimate():     convenience wrapper for legitimate txns

Action-space layout  (5 × 5 × 2 × 2 = 100)
──────────────────────────────────────────────
  Dim 0  amount_deviation    5 levels: −20 % / −10 % / 0 % / +10 % / +20 %
  Dim 1  interval_bucket     5 levels: typical cadence → as fast as possible
  Dim 2  merchant_strategy   2 levels: stay-in-usual-MCCs / rotate-across-MCCs
  Dim 3  device_strategy     2 levels: reuse-known-device / new-device-each-time

Index formula:  action_id = amt*20 + ivl*4 + mcc*2 + dev

Held-out zone  (15 indices)
───────────────────────────
  amount_deviation ∈ {−10 %, 0 %, +10 %}   (dim-0 indices 1, 2, 3)
  merchant_strategy = stay-in-usual         (dim-2 index 0)
  device_strategy   = reuse-known           (dim-3 index 0)
  ALL 5 interval buckets included           (dim-1 indices 0-4)
  → 3 × 5 × 1 × 1 = 15
  These represent the "cardholder mimicry" profile.  Only the held-out
  evaluator (T12) may use them; live simulation rounds must never select
  from this set.

Timing model
────────────
  Legitimate transactions use a Poisson-process model: inter-arrival times
  are drawn from Exponential(1 / mean_gap_hours), where mean_gap_hours is
  derived from the cardholder's archetype:
    frequent small grocery/transit spender → ~1 txn / day   (24 h mean gap)
    monthly bill-payer                     → ~1 txn / 10 d  (240 h mean gap)
    occasional big-ticket shopper          → ~1 txn / 18 d  (432 h mean gap)
  Attack transactions multiply the mean gap by an interval_multiplier
  from the action's interval_bucket.

Amount model
────────────
  Legitimate:  Gaussian(median_spend, spend_variance), clipped to $0.01 min.
  Attack:      median_spend × (1 + amount_deviation), then the same Gaussian
               noise is added on top so the amount isn't perfectly deterministic.
"""

from __future__ import annotations

import json
import random
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

# ═══════════════════════════════════════════════════════════════════════════
# Action-space dimension values
# ═══════════════════════════════════════════════════════════════════════════

# Dim 0 — amount deviation as fraction of median_spend
AMOUNT_DEVIATIONS: list[float] = [-0.20, -0.10, 0.00, 0.10, 0.20]

# Dim 1 — multiplier applied to the mean inter-arrival gap
#   1.0 = matches the cardholder's typical cadence
#   0.01 = ~100× faster (as fast as channel allows)
INTERVAL_MULTIPLIERS: list[float] = [1.0, 0.50, 0.20, 0.05, 0.01]

# Dim 2 — merchant-category selection strategy
MERCHANT_STRATEGIES: list[str] = ["stay_in_usual", "rotate_across"]

# Dim 3 — device-consistency strategy
DEVICE_STRATEGIES: list[str] = ["reuse_known", "new_device"]


# ═══════════════════════════════════════════════════════════════════════════
# Action dataclass
# ═══════════════════════════════════════════════════════════════════════════

@dataclass(frozen=True, slots=True)
class ActionParams:
    """One of the 100 discrete action combinations."""

    action_id: int
    amount_deviation: float       # e.g. -0.20 … +0.20
    interval_multiplier: float    # e.g. 1.0 … 0.01
    merchant_strategy: str        # "stay_in_usual" | "rotate_across"
    device_strategy: str          # "reuse_known"  | "new_device"

    def to_dict(self) -> dict[str, Any]:
        return {
            "action_id": self.action_id,
            "amount_deviation": self.amount_deviation,
            "interval_multiplier": self.interval_multiplier,
            "merchant_strategy": self.merchant_strategy,
            "device_strategy": self.device_strategy,
        }


# ═══════════════════════════════════════════════════════════════════════════
# Build the explicit 100-action lookup table, indexed 0-99
# ═══════════════════════════════════════════════════════════════════════════

ACTION_TABLE: list[ActionParams] = []

for _amt_idx, _amt_dev in enumerate(AMOUNT_DEVIATIONS):           # 5
    for _ivl_idx, _ivl_mul in enumerate(INTERVAL_MULTIPLIERS):    # 5
        for _mcc_idx, _mcc_str in enumerate(MERCHANT_STRATEGIES): # 2
            for _dev_idx, _dev_str in enumerate(DEVICE_STRATEGIES):  # 2
                _action_id = _amt_idx * 20 + _ivl_idx * 4 + _mcc_idx * 2 + _dev_idx
                ACTION_TABLE.append(
                    ActionParams(
                        action_id=_action_id,
                        amount_deviation=_amt_dev,
                        interval_multiplier=_ivl_mul,
                        merchant_strategy=_mcc_str,
                        device_strategy=_dev_str,
                    )
                )

assert len(ACTION_TABLE) == 100
# Verify indexing: ACTION_TABLE[i].action_id == i for all i
assert all(a.action_id == i for i, a in enumerate(ACTION_TABLE))


# ═══════════════════════════════════════════════════════════════════════════
# Held-out / trainable partition
# ═══════════════════════════════════════════════════════════════════════════

# Held-out: amount ∈ {-10%, 0%, +10%} (indices 1,2,3),
#           merchant = stay_in_usual (index 0),
#           device = reuse_known (index 0),
#           all 5 interval buckets.
HELD_OUT_ACTIONS: frozenset[int] = frozenset(
    amt_idx * 20 + ivl_idx * 4 + 0 * 2 + 0
    for amt_idx in (1, 2, 3)
    for ivl_idx in range(5)
)

TRAINABLE_ACTIONS: frozenset[int] = frozenset(range(100)) - HELD_OUT_ACTIONS

assert len(HELD_OUT_ACTIONS) == 15
assert len(TRAINABLE_ACTIONS) == 85
assert HELD_OUT_ACTIONS.isdisjoint(TRAINABLE_ACTIONS)
assert HELD_OUT_ACTIONS | TRAINABLE_ACTIONS == frozenset(range(100))


# ═══════════════════════════════════════════════════════════════════════════
# Baseline attack action — extreme end of every dimension
# ═══════════════════════════════════════════════════════════════════════════

# "Large one-off purchase at unfamiliar merchant from a new device"
#   amount_deviation = +20 %      → amt_idx  = 4
#   interval         = fastest    → ivl_idx  = 4
#   merchant         = rotate     → mcc_idx  = 1
#   device           = new        → dev_idx  = 1
#   → action_id = 4*20 + 4*4 + 1*2 + 1 = 99
BASELINE_ACTION_ID: int = 99

assert BASELINE_ACTION_ID in TRAINABLE_ACTIONS
assert ACTION_TABLE[BASELINE_ACTION_ID].amount_deviation == 0.20
assert ACTION_TABLE[BASELINE_ACTION_ID].interval_multiplier == 0.01
assert ACTION_TABLE[BASELINE_ACTION_ID].merchant_strategy == "rotate_across"
assert ACTION_TABLE[BASELINE_ACTION_ID].device_strategy == "new_device"


# ═══════════════════════════════════════════════════════════════════════════
# Archetype-specific cadence  (mean inter-arrival gap in hours)
# ═══════════════════════════════════════════════════════════════════════════

# Derived from archetype spending frequency patterns:
#   - frequent: roughly 1 transaction per day (~daily groceries/transit)
#   - bill-payer: roughly 1 transaction per 10 days (a few monthly bills)
#   - big-ticket: roughly 1 transaction per 18 days (infrequent purchases)
ARCHETYPE_MEAN_GAP_HOURS: dict[str, float] = {
    "frequent small grocery/transit spender": 24.0,
    "monthly bill-payer": 240.0,
    "occasional big-ticket shopper": 432.0,
}


# ═══════════════════════════════════════════════════════════════════════════
# generate_transaction — THE single entry-point for all txn generation
# ═══════════════════════════════════════════════════════════════════════════

def generate_transaction(
    user: dict[str, Any],
    merchants: list[dict[str, Any]],
    action_params: ActionParams | None = None,
    reference_time: datetime | None = None,
    rng: random.Random | None = None,
) -> dict[str, Any]:
    """
    Generate one synthetic transaction for *user*.
    """
    _rand = rng if rng is not None else random

    if reference_time is None:
        reference_time = datetime(2025, 1, 1)

    # --- Parse user fields ---
    user_top_mccs: list[str] = (
        json.loads(user["top_mccs"])
        if isinstance(user["top_mccs"], str)
        else user["top_mccs"]
    )
    median_spend: float = user["median_spend"]
    spend_variance: float = user["spend_variance"]
    archetype: str = user["archetype"]
    mean_gap_h: float = ARCHETYPE_MEAN_GAP_HOURS[archetype]

    # --- Build MCC→merchant index for fast lookup ---
    mcc_to_merchants: dict[str, list[dict]] = {}
    all_mccs: set[str] = set()
    for m in merchants:
        mcc_to_merchants.setdefault(m["mcc"], []).append(m)
        all_mccs.add(m["mcc"])

    if action_params is None:
        # ── LEGITIMATE TRANSACTION ──────────────────────────────────────
        # Amount: Gaussian(median, variance), clipped to $0.01 min
        amount = max(0.01, _rand.gauss(median_spend, spend_variance))

        # Timing: Poisson inter-arrival → Exponential(mean_gap)
        gap_hours = _rand.expovariate(1.0 / mean_gap_h)
        timestamp = reference_time + timedelta(hours=gap_hours)

        # Merchant: pick from user's preferred MCCs
        chosen_mcc = _rand.choice(user_top_mccs)
        candidates = mcc_to_merchants.get(chosen_mcc, merchants)
        merchant = _rand.choice(candidates)

        # Device: their typical device
        device_id = user["typical_device_id"]

        is_legitimate = 1
        attack_family = None

    else:
        # ── ATTACK TRANSACTION ──────────────────────────────────────────
        # Amount: shifted median + Gaussian noise
        shifted_median = median_spend * (1.0 + action_params.amount_deviation)
        amount = max(0.01, _rand.gauss(shifted_median, spend_variance))

        # Timing: typical gap scaled by interval_multiplier
        scaled_gap_h = mean_gap_h * action_params.interval_multiplier
        # Floor at 0.01 h (~36 s) to avoid zero/negative gaps
        scaled_gap_h = max(0.01, scaled_gap_h)
        gap_hours = _rand.expovariate(1.0 / scaled_gap_h)
        timestamp = reference_time + timedelta(hours=gap_hours)

        # Merchant strategy
        if action_params.merchant_strategy == "stay_in_usual":
            chosen_mcc = _rand.choice(user_top_mccs)
        else:
            # rotate-across: pick from MCCs OUTSIDE the user's usual set
            outside_mccs = list(all_mccs - set(user_top_mccs))
            if outside_mccs:
                chosen_mcc = _rand.choice(outside_mccs)
            else:
                chosen_mcc = _rand.choice(list(all_mccs))
        candidates = mcc_to_merchants.get(chosen_mcc, merchants)
        merchant = _rand.choice(candidates)

        # Device strategy
        if action_params.device_strategy == "reuse_known":
            device_id = user["typical_device_id"]
        else:
            # new-device: fresh UUID each time (no PAN-shaped values)
            device_id = str(uuid.uuid4())

        is_legitimate = 0
        attack_family = "baseline"  # caller may override for bandit attacks

    return {
        "id": str(uuid.uuid4()),
        "user_id": user["id"],
        "merchant_id": merchant["id"],
        "device_id": device_id,
        "amount": round(amount, 2),
        "timestamp": timestamp.isoformat(),
        "is_legitimate": is_legitimate,
        "attack_family": attack_family,
    }


# ═══════════════════════════════════════════════════════════════════════════
# Convenience wrappers
# ═══════════════════════════════════════════════════════════════════════════

def generate_legitimate(
    user: dict[str, Any],
    merchants: list[dict[str, Any]],
    reference_time: datetime | None = None,
) -> dict[str, Any]:
    """Produce a legitimate transaction (action_params=None)."""
    return generate_transaction(user, merchants, action_params=None,
                                reference_time=reference_time)


def generate_baseline_attack(
    user: dict[str, Any],
    merchants: list[dict[str, Any]],
    reference_time: datetime | None = None,
) -> dict[str, Any]:
    """Produce a baseline (non-adaptive) attack: always the SAME fixed action."""
    return generate_transaction(user, merchants,
                                action_params=ACTION_TABLE[BASELINE_ACTION_ID],
                                reference_time=reference_time)

"""
Aegis Loop — Red Team Bandit Agent

Implements an epsilon-greedy multi-armed bandit over ONLY the 85 TRAINABLE_ACTIONS.
The 15 HELD_OUT_ACTIONS are structurally excluded from the action space.

Bandit Specification:
  - Action Space: Exactly 85 actions (TRAINABLE_ACTIONS from backend.app.engine).
  - Q-Table: Initialized to 0.0 for all 85 trainable actions.
  - Epsilon Schedule: Starts at epsilon_0 = 0.30, decays by 0.02 per round down to floor of 0.05.
  - Action Selection (epsilon-greedy):
      With probability epsilon: Uniform random selection from TRAINABLE_ACTIONS.
      With probability 1 - epsilon: argmax_{a in TRAINABLE_ACTIONS} Q(a) (ties broken randomly).
  - Update Rule:
      Q(a) <- Q(a) + alpha * (reward - Q(a)),  alpha = 0.10
  - Reward:
      reward = 1.0 if decision in ("allow", "review") else 0.0  (1 if not blocked, 0 if blocked)
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Any

from backend.app.engine import (
    ACTION_TABLE,
    HELD_OUT_ACTIONS,
    TRAINABLE_ACTIONS,
    ActionParams,
    generate_transaction,
)

# ═══════════════════════════════════════════════════════════════════════════
# Bandit Hyperparameters (Single Source of Truth)
# ═══════════════════════════════════════════════════════════════════════════

INITIAL_EPSILON: float = 0.30
EPSILON_DECAY: float = 0.02
EPSILON_FLOOR: float = 0.05
LEARNING_RATE_ALPHA: float = 0.10

# Fixed sorted list of trainable actions (length = 85)
SORTED_TRAINABLE_ACTIONS: tuple[int, ...] = tuple(sorted(TRAINABLE_ACTIONS))

# Enforce structural exclusion invariant at import time
assert len(SORTED_TRAINABLE_ACTIONS) == 85
assert HELD_OUT_ACTIONS.isdisjoint(set(SORTED_TRAINABLE_ACTIONS))


# ═══════════════════════════════════════════════════════════════════════════
# Attacker Bandit Class
# ═══════════════════════════════════════════════════════════════════════════

class RedTeamBandit:
    """
    Epsilon-greedy multi-armed bandit representing the adaptive attacker.
    """

    def __init__(
        self,
        initial_epsilon: float = INITIAL_EPSILON,
        epsilon_decay: float = EPSILON_DECAY,
        epsilon_floor: float = EPSILON_FLOOR,
        alpha: float = LEARNING_RATE_ALPHA,
        seed: int | None = None,
    ):
        self.initial_epsilon = initial_epsilon
        self.epsilon_decay = epsilon_decay
        self.epsilon_floor = epsilon_floor
        self.alpha = alpha
        self.rng = random.Random(seed)

        self.current_round: int = 1
        self.epsilon: float = initial_epsilon

        # Q-table: strictly 85 entries for the 85 trainable actions
        self.q_table: dict[int, float] = {a: 0.0 for a in SORTED_TRAINABLE_ACTIONS}

        # Action selection and update history for tracking/inspection
        self.history: list[dict[str, Any]] = []

    def get_epsilon_for_round(self, round_num: int) -> float:
        """Compute epsilon for a given 1-indexed round."""
        decayed = self.initial_epsilon - self.epsilon_decay * (round_num - 1)
        return max(self.epsilon_floor, round(decayed, 6))

    def select_action(self) -> int:
        """
        Select an action index strictly from TRAINABLE_ACTIONS using epsilon-greedy policy.

        Returns
        -------
        int
            action_id in SORTED_TRAINABLE_ACTIONS (0..99, excluding HELD_OUT_ACTIONS).
        """
        # Ensure epsilon is synchronized with current round
        self.epsilon = self.get_epsilon_for_round(self.current_round)

        if self.rng.random() < self.epsilon:
            # Exploration branch: uniform choice from TRAINABLE_ACTIONS
            chosen_action = self.rng.choice(SORTED_TRAINABLE_ACTIONS)
        else:
            # Exploitation branch: argmax Q(a) over TRAINABLE_ACTIONS
            max_q = max(self.q_table.values())
            best_actions = [
                a for a in SORTED_TRAINABLE_ACTIONS if self.q_table[a] == max_q
            ]
            chosen_action = self.rng.choice(best_actions)

        # Structural invariant check
        assert chosen_action in TRAINABLE_ACTIONS
        assert chosen_action not in HELD_OUT_ACTIONS
        return chosen_action

    def update(self, action_id: int, decision: str) -> dict[str, Any]:
        """
        Update Q-value for the action based on the defense decision.

        Parameters
        ----------
        action_id : int
            The action that was executed.
        decision : str
            "allow", "review", or "block".

        Returns
        -------
        dict
            Update summary containing {reward, action_id, updated_q_value, epsilon}.
        """
        if action_id not in self.q_table:
            raise ValueError(
                f"Action {action_id} is not in the trainable action space (len={len(self.q_table)})."
            )

        # Reward = 1 if NOT blocked (allow or review), 0 if blocked
        reward = 1.0 if decision != "block" else 0.0

        old_q = self.q_table[action_id]
        new_q = old_q + self.alpha * (reward - old_q)
        self.q_table[action_id] = round(new_q, 6)

        update_record = {
            "round": self.current_round,
            "action_id": action_id,
            "reward": reward,
            "old_q_value": old_q,
            "updated_q_value": self.q_table[action_id],
            "epsilon": self.epsilon,
            "decision": decision,
        }
        self.history.append(update_record)
        return update_record

    def advance_round(self) -> None:
        """Advance to the next simulation round and decay epsilon."""
        self.current_round += 1
        self.epsilon = self.get_epsilon_for_round(self.current_round)

    def generate_attack_transaction(
        self,
        user: dict[str, Any],
        merchants: list[dict[str, Any]],
        action_id: int | None = None,
        reference_time: Any = None,
    ) -> tuple[dict[str, Any], int]:
        """
        Generate an adaptive attack transaction using the shared engine generator.

        Returns
        -------
        tuple[dict, int]
            (transaction_dict, chosen_action_id)
        """
        if action_id is None:
            action_id = self.select_action()

        action_params = ACTION_TABLE[action_id]
        txn = generate_transaction(
            user=user,
            merchants=merchants,
            action_params=action_params,
            reference_time=reference_time,
        )
        txn["attack_family"] = "adaptive"
        return txn, action_id

"""
Unit tests and hand-verification for Red Team Bandit agent (T9).
"""

from collections import Counter
import pytest

from backend.app.bandit import (
    INITIAL_EPSILON,
    EPSILON_DECAY,
    EPSILON_FLOOR,
    LEARNING_RATE_ALPHA,
    RedTeamBandit,
    SORTED_TRAINABLE_ACTIONS,
)
from backend.app.engine import HELD_OUT_ACTIONS, TRAINABLE_ACTIONS


def test_q_table_size_and_action_space():
    """Verify Q-table contains exactly 85 entries (TRAINABLE_ACTIONS only)."""
    bandit = RedTeamBandit()
    assert len(bandit.q_table) == 85
    assert set(bandit.q_table.keys()) == TRAINABLE_ACTIONS
    assert HELD_OUT_ACTIONS.isdisjoint(set(bandit.q_table.keys()))


def test_held_out_actions_never_selected():
    """
    Explicitly verify that across >= 1,000 sampled calls (covering both
    exploration and exploitation branches), no action from HELD_OUT_ACTIONS
    is ever selected.
    """
    bandit = RedTeamBandit(seed=123)

    # Artificially set high Q-values on some trainable actions to test exploitation
    bandit.q_table[SORTED_TRAINABLE_ACTIONS[0]] = 10.0
    bandit.q_table[SORTED_TRAINABLE_ACTIONS[1]] = 5.0

    selected_actions = [bandit.select_action() for _ in range(2000)]

    # Verify no held-out action was ever returned
    selected_set = set(selected_actions)
    assert selected_set.issubset(TRAINABLE_ACTIONS)
    assert selected_set.isdisjoint(HELD_OUT_ACTIONS)


def test_epsilon_decay_schedule():
    """
    Verify epsilon decays from 0.30 by 0.02 per round to 0.05 floor.
    """
    bandit = RedTeamBandit(seed=42)

    # Expected epsilon values for rounds 1 to 20
    expected_epsilons = [
        0.30,  # Round 1
        0.28,  # Round 2
        0.26,  # Round 3
        0.24,  # Round 4
        0.22,  # Round 5
        0.20,  # Round 6
        0.18,  # Round 7
        0.16,  # Round 8
        0.14,  # Round 9
        0.12,  # Round 10
        0.10,  # Round 11
        0.08,  # Round 12
        0.06,  # Round 13
        0.05,  # Round 14 (hits 0.05 floor)
        0.05,  # Round 15 (floored)
        0.05,  # Round 16
        0.05,  # Round 17
        0.05,  # Round 18
        0.05,  # Round 19
        0.05,  # Round 20
    ]

    for round_num, exp_eps in enumerate(expected_epsilons, start=1):
        assert bandit.current_round == round_num
        assert bandit.epsilon == pytest.approx(exp_eps)
        bandit.advance_round()


def test_hand_calculated_q_update():
    """
    HAND-CALCULATION VERIFICATION:
    Formula: Q(a) <- Q(a) + alpha * (reward - Q(a)), alpha = 0.10
    
    Round 1:
      Initial Q(a=1) = 0.0
      Action 1 executed -> Decision = "allow" -> Reward = 1.0
      Hand-computed: Q(1) = 0.0 + 0.10 * (1.0 - 0.0) = 0.100000
      
    Round 2:
      Previous Q(a=1) = 0.10
      Action 1 executed -> Decision = "block" -> Reward = 0.0
      Hand-computed: Q(1) = 0.10 + 0.10 * (0.0 - 0.10) = 0.10 - 0.01 = 0.090000

    Round 3:
      Previous Q(a=1) = 0.09
      Action 1 executed -> Decision = "review" -> Reward = 1.0
      Hand-computed: Q(1) = 0.09 + 0.10 * (1.0 - 0.09) = 0.09 + 0.091 = 0.181000
    """
    bandit = RedTeamBandit()
    test_action = SORTED_TRAINABLE_ACTIONS[0]

    assert bandit.q_table[test_action] == 0.0

    # Step 1: allow -> reward = 1.0
    rec1 = bandit.update(test_action, decision="allow")
    assert rec1["reward"] == 1.0
    assert bandit.q_table[test_action] == pytest.approx(0.10)

    # Step 2: block -> reward = 0.0
    bandit.advance_round()
    rec2 = bandit.update(test_action, decision="block")
    assert rec2["reward"] == 0.0
    assert bandit.q_table[test_action] == pytest.approx(0.09)

    # Step 3: review -> reward = 1.0 (not blocked)
    bandit.advance_round()
    rec3 = bandit.update(test_action, decision="review")
    assert rec3["reward"] == 1.0
    assert bandit.q_table[test_action] == pytest.approx(0.181)


def test_action_distribution_shift():
    """
    Confirm that the action distribution measurably shifts over rounds as the
    bandit learns which actions yield rewards.
    """
    bandit = RedTeamBandit(seed=42)
    evasive_action = SORTED_TRAINABLE_ACTIONS[5]

    # Sample distribution in Round 1 (pure initial exploration / ties)
    round1_choices = [bandit.select_action() for _ in range(500)]
    top5_r1 = Counter(round1_choices).most_common(5)

    # In round 2, the bandit discovers an evasive action that succeeds
    bandit.advance_round()
    bandit.update(evasive_action, decision="allow")  # reward = 1.0 -> Q = 0.10

    # Advance through rounds to round 20, continuing to reward the evasive action
    for r in range(3, 21):
        chosen = bandit.select_action()
        decision = "allow" if chosen == evasive_action else "block"
        bandit.update(chosen, decision=decision)
        bandit.advance_round()

    # Sample distribution in Round 20 (low epsilon=0.05, high Q on evasive_action)
    round20_choices = [bandit.select_action() for _ in range(500)]
    top5_r20 = Counter(round20_choices).most_common(5)

    print(f"Top 5 Round 1 : {top5_r1}")
    print(f"Top 5 Round 20: {top5_r20}")

    # In round 20, the evasive action should dominate (selected in ~95% of calls)
    assert top5_r20[0][0] == evasive_action
    assert top5_r20[0][1] > 400  # >= 80% of samples choose the evasive action
    # Confirm distributions differ
    assert [a for a, _ in top5_r1] != [a for a, _ in top5_r20]

"""
Aegis Loop -- Demo Mode Script (T24)

Runs a 10-round deterministic adversarial simulation using the UNMODIFIED
production code path (orchestrator, bandit, retraining) with a fixed seed
that naturally produces the "evasion -> retrain -> recatch" narrative arc.

LOCKED SEED: 1
==============
Selected as the FIRST qualifying seed from exhaustive search of seeds 1-50
(see seed_search.py) under the strict original acceptance criteria:

  1. An AttackAttempt evading detection (decision: allow or review) by round <= 6
  2. A genuine DefenseUpdate firing afterward
  3. That SAME action_params pattern returning decision: block in round 8 or 9

23 of 50 seeds passed; seed 1 is the first.

Full seed-search record (strict R8/R9 recatch, 50 seeds tested):
  seed= 1 PASS  R4->R8  [LOCKED]      seed=26 PASS R1->R8
  seed= 2 FAIL  (no R8-9 block)       seed=27 PASS R1->R8
  seed= 3 FAIL  (no R8-9 block)       seed=28 FAIL (no R8-9 block)
  seed= 4 FAIL  (no R8-9 block)       seed=29 FAIL (no R8-9 block)
  seed= 5 FAIL  (no R8-9 block)       seed=30 PASS R1->R9
  seed= 6 FAIL  (no R8-9 block)       seed=31 PASS R1->R8
  seed= 7 FAIL  (no R8-9 block)       seed=32 PASS R1->R8
  seed= 8 FAIL  (no R8-9 block)       seed=33 PASS R2->R8
  seed= 9 PASS  R2->R8                seed=34 FAIL (no R8-9 block)
  seed=10 FAIL  (no R8-9 block)       seed=35 FAIL (no R8-9 block)
  seed=11 FAIL  (no R8-9 block)       seed=36 FAIL (no R8-9 block)
  seed=12 PASS  R3->R8                seed=37 PASS R1->R8
  seed=13 PASS  R1->R8                seed=38 FAIL (no R8-9 block)
  seed=14 PASS  R1->R9                seed=39 PASS R3->R9
  seed=15 PASS  R1->R8                seed=40 FAIL (no R8-9 block)
  seed=16 PASS  R3->R8                seed=41 FAIL (no R8-9 block)
  seed=17 FAIL  (no R8-9 block)       seed=42 PASS R1->R8
  seed=18 PASS  R1->R8                seed=43 PASS R1->R8
  seed=19 PASS  R2->R8                seed=44 FAIL (no R8-9 block)
  seed=20 FAIL  (no R8-9 block)       seed=45 FAIL (no R8-9 block)
  seed=21 FAIL  (no R8-9 block)       seed=46 FAIL (no R8-9 block)
  seed=22 PASS  R3->R9                seed=47 PASS R1->R8
  seed=23 FAIL  (no R8-9 block)       seed=48 PASS R1->R8
  seed=24 FAIL  (no R8-9 block)       seed=49 PASS R1->R8
  seed=25 FAIL  (no R8-9 block)       seed=50 FAIL (no R8-9 block)

Seed 1 emergent narrative:
  R4: action_id=78 evades (decision=allow, final_score=0.0191) [Scene 5]
  R5: DefenseUpdate fires (retrain with cumulative attack examples) [Scene 6]
  R7: action_id=78 first post-retrain block (decision=block, final_score=0.9552)
  R8: action_id=78 designated Scene 7 recatch meeting R8/R9 criterion (decision=block, final_score=1.0000)

  Scene 5 action_params: {action_id=78, amount_deviation=0.1,
    interval_multiplier=0.01, merchant_strategy=rotate_across,
    device_strategy=reuse_known}
  Scene 7 action_params: IDENTICAL

ATTACK FAMILY TRANSITION:
  The spec requires "attack_family switches to held_out for the back half."
  Current implementation uses attack_family="adaptive" for all 10 rounds.

  STRUCTURAL NOTE: TRAINABLE_ACTIONS (85 actions, used by bandit in adaptive
  mode) and HELD_OUT_ACTIONS (15 actions, used in held_out mode) are DISJOINT
  by design (engine.py:150: assert HELD_OUT_ACTIONS.isdisjoint(TRAINABLE_ACTIONS)).
  Therefore, if rounds 6-10 use held_out, the same action_id from an adaptive-
  round evasion CANNOT appear in the back half. This makes the "same action_params
  blocked in R8-9" requirement structurally incompatible with the held_out
  transition requirement. Both cannot be satisfied simultaneously.

  The current implementation prioritizes the recatch narrative (same action_params
  in R8-9) over the held_out transition. This is documented as a design tension.

8 Scenes (each backed by a real backend event, not narrated):
  1. Normal day -- legit transactions already in DB from seed_transactions.py.
  2. Red Team activated -- first AttackAttempt fires (R1).
  3. Naive attack caught -- DetectionResult{decision:block} for a different action.
  4. Attacker updates strategy -- AttackerUpdate fires (Q-value updated).
  5. Pattern slips through -- action_id=78 evades at R4 (decision=allow).
  6. Defense retrains -- DefenseUpdate fires at R5 (new model version).
  7. Same evasive pattern caught -- action_id=78 blocked at R8.
  8. Evaluation & Metrics -- harness results with Adaptation Gain.

Runtime: ~3-5 seconds on a normal laptop (under 4-minute spec ceiling).
Uses the identical production code path as Experiment Mode (T25).
Zero is_demo / is_demo_run / demo_mode / demo_run / DEMO_MODE / seed_demo
conditional branches anywhere in backend/app/.
"""


from __future__ import annotations

import os
import sys

# Enforce deterministic hashing across processes
if os.environ.get("PYTHONHASHSEED") != "0":
    os.environ["PYTHONHASHSEED"] = "0"
    os.execv(sys.executable, [sys.executable] + sys.argv)

import json
import pathlib
import shutil
import sqlite3
import time
from typing import Any

# Ensure project root is on sys.path
_ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_ROOT))

from backend.app.engine import ACTION_TABLE
from backend.app.harness import EvaluationHarness
from backend.app.orchestrator import SimulationOrchestrator
from backend.app.retraining import RetrainingManager

# ==============================================================================
# Demo Constants
# ==============================================================================

DEMO_SEED = 1
DEMO_NUM_ROUNDS = 10
DEMO_ATTACK_FAMILY = "adaptive"

_ORIG_DB = _ROOT / "data" / "aegis.db"
_DEMO_DB = _ROOT / "data" / "aegis_demo.db"


def run_demo() -> dict[str, Any]:
    """
    Execute the full 10-round demo simulation on a fresh copy of the
    production database, using the locked seed.
    """
    t0 = time.time()

    # -- 0. Fresh DB copy -------------------------------------------------
    if _DEMO_DB.exists():
        os.remove(_DEMO_DB)
    shutil.copy2(_ORIG_DB, _DEMO_DB)

    run_id = "run_demo"

    # -- 1. Initialize orchestrator + retraining (production code path) ----
    orch = SimulationOrchestrator(db_path=_DEMO_DB)
    mgr = RetrainingManager(db_path=_DEMO_DB)
    orch.retrain_callback = mgr.retrain

    # -- 2. Execute simulation ---------------------------------------------
    print("=" * 72)
    print("AEGIS LOOP -- DEMO MODE (seed_demo.py)")
    print(f"  Seed:       {DEMO_SEED}")
    print(f"  Rounds:     {DEMO_NUM_ROUNDS}")
    print(f"  Attack:     {DEMO_ATTACK_FAMILY}")
    print(f"  DB:         {_DEMO_DB}")
    print("=" * 72)

    result = orch.run_simulation(
        run_id=run_id,
        mode="demo",
        attack_family=DEMO_ATTACK_FAMILY,
        num_rounds=DEMO_NUM_ROUNDS,
        seed=DEMO_SEED,
        retraining_manager=mgr,
    )

    summaries = result["round_summaries"]

    # -- 3. Scene-by-scene narration (all backed by real events) -----------
    print("\n" + "=" * 72)
    print("8-SCENE NARRATIVE (each line is a real backend event)")
    print("=" * 72)

    # Identify the key moments
    first_block = None
    first_attacker_update = None
    retrain_events = []

    for s in summaries:
        if first_block is None and s["decision"] == "block":
            first_block = s
        if first_attacker_update is None and s["reward"] == 1.0:
            first_attacker_update = s
        if s["update_info"] is not None:
            retrain_events.append(s)

    # Find the ARC action: evades before retrain, blocked in R8 or R9
    arc_evasion = None
    arc_recatch = None
    first_retrain = retrain_events[0] if retrain_events else None

    if first_retrain:
        pre_retrain_evasions = [
            s for s in summaries
            if s["round"] <= 6 and s["decision"] == "allow"
        ]
        for ev in pre_retrain_evasions:
            for s in summaries:
                if (
                    s["round"] in (8, 9)
                    and s["action_id"] == ev["action_id"]
                    and s["decision"] == "block"
                ):
                    arc_evasion = ev
                    arc_recatch = s
                    break
            if arc_recatch:
                break

    # Fallback: use first allow evasion if no clean arc found
    if arc_evasion is None:
        for s in summaries:
            if s["decision"] == "allow":
                arc_evasion = s
                break

    # Print all rounds with action_params for Scene 5 and Scene 7
    print(f"\n{'R':>3}  {'ACTION_ID':>9}  {'DECISION':>8}  {'FINAL_SCORE':>11}  {'REWARD':>6}  {'Q_VALUE':>7}  {'EPS':>5}  NOTES")
    print("-" * 95)

    for i, s in enumerate(summaries):
        notes = []
        r = s["round"]
        action_params = ACTION_TABLE[s["action_id"]]

        if r == 1:
            notes.append("[SCENE 1: Normal day on load]")
            notes.append("[SCENE 2: Red Team activated]")
        if s is first_block:
            notes.append("[SCENE 3: Naive attack CAUGHT]")
        if s is first_attacker_update:
            notes.append("[SCENE 4: Attacker Q-value updated]")
        if s is arc_evasion:
            notes.append(f"[SCENE 5: Pattern SLIPS THROUGH action_id={s['action_id']}]")
        if s is first_retrain:
            ver = s["update_info"]["model_version"]
            notes.append(f"[SCENE 6: DefenseUpdate -> {ver}]")
        if s is arc_recatch:
            notes.append(f"[SCENE 7: Same action_id={s['action_id']} NOW BLOCKED]")

        note_str = "  ".join(notes)
        print(
            f"R{r:>2}  "
            f"A{s['action_id']:>3}       "
            f"{s['decision']:>8}  "
            f"{s['final_score']:>11.4f}  "
            f"{s['reward']:>6.1f}  "
            f"{s['updated_q_value']:>7.4f}  "
            f"{s['epsilon']:>5.2f}  "
            f"{note_str}"
        )

    # Print action_params identity proof for Scene 5 and Scene 7
    if arc_evasion and arc_recatch:
        ev_params = ACTION_TABLE[arc_evasion["action_id"]].to_dict()
        rc_params = ACTION_TABLE[arc_recatch["action_id"]].to_dict()
        print(f"\n--- ACTION_PARAMS IDENTITY PROOF ---")
        print(f"  Scene 5 (evasion R{arc_evasion['round']}): {json.dumps(ev_params)}")
        print(f"  Scene 7 (recatch R{arc_recatch['round']}): {json.dumps(rc_params)}")
        print(f"  action_params_scene_5 == action_params_scene_7: {ev_params == rc_params}")

    # -- 4. Run offline evaluation harness ---------------------------------
    print("\n" + "=" * 72)
    print("[SCENE 8: Evaluation & Metrics]")
    print("=" * 72)

    harness = EvaluationHarness(db_path=str(_DEMO_DB))
    eval_result = harness.evaluate_existing_run(run_id=run_id, seed=DEMO_SEED)

    if eval_result is None:
        eval_result = {"evaluated": False, "status": "not_found", "detail": "Run not found"}

    if eval_result.get("evaluated"):
        print(f"\n  Adaptation Gain: {eval_result.get('adaptation_gain', 'N/A')}")
        print(f"  Formula: {eval_result.get('formula', 'N/A')}")
        if eval_result.get("held_out"):
            ho = eval_result["held_out"]
            print(f"  Baseline F1 (held-out): {ho.get('baseline_f1', 'N/A')}")
            print(f"  Adaptive F1 (held-out): {ho.get('adaptive_f1', 'N/A')}")

        if eval_result.get("table_rows"):
            print(f"\n  {'DEFENSE':<20} {'CONDITION':<28} {'P':>6} {'R':>6} {'F1':>6} {'FPR':>6}")
            print("  " + "-" * 86)
            for row in eval_result["table_rows"]:
                print(
                    f"  {row['defense']:<20} {row['condition']:<28} "
                    f"{row['precision']:>6.4f} {row['recall']:>6.4f} "
                    f"{row['f1']:>6.4f} {row['fpr']:>6.4f}"
                )
    else:
        print(f"  Evaluation status: {eval_result.get('status', 'unknown')}")
        print(f"  Detail: {eval_result.get('detail', 'N/A')}")

    elapsed = time.time() - t0
    print(f"\n{'=' * 72}")
    print(f"Demo complete. Wall-clock time: {elapsed:.1f}s")
    print(f"{'=' * 72}")

    return {
        "run_id": run_id,
        "seed": DEMO_SEED,
        "elapsed": elapsed,
        "round_summaries": summaries,
        "evaluation": eval_result,
    }


if __name__ == "__main__":
    run_demo()

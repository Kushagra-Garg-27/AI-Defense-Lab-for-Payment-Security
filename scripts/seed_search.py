"""
T24 PART A — Corrected Seed Search (strict original criteria)

For each seed 1–50, run the UNMODIFIED production simulation (10 rounds, adaptive)
and check the real event log for ALL THREE original criteria:

  1. An AttackAttempt evading detection (decision: allow or review) by round <= 6
  2. A genuine DefenseUpdate firing AFTER the evasion
  3. That SAME action_params pattern returning decision: block in round 8 or 9

Round 8 or 9 is the EXACT requirement — not "any round after retrain".
"""

import json
import os
import pathlib
import shutil
import sqlite3
import sys
import time

_ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_ROOT))

from backend.app.engine import ACTION_TABLE
from backend.app.orchestrator import SimulationOrchestrator
from backend.app.retraining import RetrainingManager

_ORIG_DB = _ROOT / "data" / "aegis.db"
_SCRATCH_DB = _ROOT / "data" / "aegis_seed_search.db"


def search_seed(seed: int) -> dict:
    """Run 10-round adaptive simulation on `seed` and check strict criteria."""
    shutil.copy2(_ORIG_DB, _SCRATCH_DB)

    run_id = f"seed_search_{seed}"
    orch = SimulationOrchestrator(db_path=_SCRATCH_DB)
    mgr = RetrainingManager(db_path=_SCRATCH_DB)
    orch.retrain_callback = mgr.retrain

    result = orch.run_simulation(
        run_id=run_id,
        mode="simulation",
        attack_family="adaptive",
        num_rounds=10,
        seed=seed,
        retraining_manager=mgr,
    )

    summaries = result["round_summaries"]

    # Build full record for each round
    round_records = []
    for s in summaries:
        ap = ACTION_TABLE[s["action_id"]]
        round_records.append({
            "round": s["round"],
            "action_id": s["action_id"],
            "action_params": ap.to_dict(),
            "decision": s["decision"],
            "final_score": s["final_score"],
            "reward": s["reward"],
            "updated_q_value": s["updated_q_value"],
            "epsilon": s["epsilon"],
            "retrain": s["update_info"] is not None,
            "retrain_version": s["update_info"]["model_version"] if s["update_info"] else None,
        })

    # --- Criterion 1: Evasion (decision == 'allow') by round <= 6 ---
    evasions = [r for r in round_records if r["round"] <= 6 and r["decision"] == "allow"]
    if not evasions:
        return {
            "seed": seed, "passed": False,
            "reason": "No evasion (allow) by round <= 6",
            "rounds": round_records,
        }

    # --- Criterion 2: DefenseUpdate fires strictly AFTER evasion ---
    retrain_rounds = [r["round"] for r in round_records if r["retrain"]]

    # --- Criterion 3: SAME action_id blocked in round 8 or 9 (strict) ---
    # Check each evasion candidate
    for ev in evasions:
        ev_round = ev["round"]
        ev_action_id = ev["action_id"]
        ev_action_params = ev["action_params"]

        # Must have a retrain strictly after the evasion
        retrains_after = [rt for rt in retrain_rounds if rt > ev_round]

        if not retrains_after:
            continue  # Try next evasion

        # Check rounds 8 and 9 specifically for same action_id with block
        for r in round_records:
            if r["round"] in (8, 9) and r["action_id"] == ev_action_id and r["decision"] == "block":
                # Verify action_params identity
                params_match = (r["action_params"] == ev_action_params)
                first_retrain_after = retrains_at_or_after[0]
                return {
                    "seed": seed,
                    "passed": True,
                    "reason": (
                        f"PASS: Evasion R{ev_round}(action_id={ev_action_id}, "
                        f"decision={ev['decision']}, fs={ev['final_score']:.4f}), "
                        f"retrain at R{first_retrain_after}, "
                        f"recatch R{r['round']}(action_id={r['action_id']}, "
                        f"decision={r['decision']}, fs={r['final_score']:.4f}), "
                        f"params_match={params_match}"
                    ),
                    "evasion": ev,
                    "recatch": r,
                    "retrain_round": first_retrain_after,
                    "params_match": params_match,
                    "rounds": round_records,
                }

    # No qualifying recatch in R8-9
    # Report what DID happen for the first evasion's action_id in R8-9
    first_ev = evasions[0]
    r8_9_same = [
        (r["round"], r["action_id"], r["decision"], r["final_score"])
        for r in round_records
        if r["round"] in (8, 9) and r["action_id"] == first_ev["action_id"]
    ]
    all_same_later = [
        (r["round"], r["action_id"], r["decision"], r["final_score"])
        for r in round_records
        if r["round"] > first_ev["round"] and r["action_id"] == first_ev["action_id"]
    ]

    return {
        "seed": seed,
        "passed": False,
        "reason": (
            f"Evasion R{first_ev['round']}(action_id={first_ev['action_id']}, "
            f"decision={first_ev['decision']}), retrain at {retrain_rounds}, "
            f"but action_id={first_ev['action_id']} NOT blocked in R8-9. "
            f"R8-9 occurrences: {r8_9_same}. "
            f"All later occurrences: {all_same_later}"
        ),
        "rounds": round_records,
    }


def main():
    print("=" * 90)
    print("T24 CORRECTED SEED SEARCH -- Strict R8/R9 recatch requirement")
    print("Seeds 1-50, 10-round adaptive simulation each")
    print("=" * 90)

    t0 = time.time()
    results = []

    for seed in range(1, 51):
        try:
            res = search_seed(seed)
        except Exception as e:
            res = {"seed": seed, "passed": False, "reason": f"EXCEPTION: {e}", "rounds": []}

        results.append(res)
        status = "PASS" if res.get("passed") else "FAIL"
        print(f"  seed={seed:>2} [{status}]  {res['reason']}")

    # Summary
    passing = [r for r in results if r.get("passed")]
    print(f"\n{'=' * 90}")
    print(f"PASSING SEEDS (strict R8/R9): {len(passing)} out of {len(results)}")
    for p in passing:
        ev = p["evasion"]
        rc = p["recatch"]
        print(
            f"  seed={p['seed']:>2}  "
            f"evasion=R{ev['round']}(aid={ev['action_id']},dec={ev['decision']},fs={ev['final_score']:.4f})  "
            f"retrain=R{p['retrain_round']}  "
            f"recatch=R{rc['round']}(aid={rc['action_id']},dec={rc['decision']},fs={rc['final_score']:.4f})  "
            f"params_match={p['params_match']}"
        )

    if passing:
        # Select FIRST passing seed
        best = passing[0]
        ev = best["evasion"]
        rc = best["recatch"]
        print(f"\nFIRST QUALIFYING SEED: {best['seed']}")
        print(f"  Scene 5 (evasion): R{ev['round']}  action_id={ev['action_id']}  decision={ev['decision']}  final_score={ev['final_score']:.4f}")
        print(f"  Scene 6 (retrain): R{best['retrain_round']}")
        print(f"  Scene 7 (recatch): R{rc['round']}  action_id={rc['action_id']}  decision={rc['decision']}  final_score={rc['final_score']:.4f}")
        print(f"  action_params match: {best['params_match']}")
        print(f"\n  Scene 5 action_params: {json.dumps(ev['action_params'], indent=2)}")
        print(f"  Scene 7 action_params: {json.dumps(rc['action_params'], indent=2)}")
    else:
        print("\nNO SEED 1-50 satisfies the strict R8/R9 recatch requirement.")
        print("This is reported plainly per spec. T9/T11 parameters are NOT modified.")

    print(f"{'=' * 90}")

    elapsed = time.time() - t0
    print(f"\nSeed search completed in {elapsed:.1f}s ({len(results)} seeds tested)")

    # Cleanup
    if _SCRATCH_DB.exists():
        os.remove(_SCRATCH_DB)


if __name__ == "__main__":
    main()

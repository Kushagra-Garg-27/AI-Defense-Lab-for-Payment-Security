"""
Aegis Loop — Run Evaluation Harness (T12)

Executes a 30-round simulation run and evaluates Baseline vs. Adaptive defense
across Known attacks, Evolved strategies, and Held-out family.

Usage:
    python scripts/run_evaluation_harness.py
"""

import sys
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from backend.app.harness import EvaluationHarness

def main():
    print("=" * 80)
    print("AEGIS LOOP — 30-ROUND OFFLINE EVALUATION HARNESS")
    print("=" * 80)

    harness = EvaluationHarness()
    results = harness.run_evaluation(num_rounds=30, seed=42, num_held_out_samples=100)

    print(f"\nRun ID: {results['run_id']} ({results['num_rounds']} rounds completed)")
    print("\n" + "-" * 80)
    print(f"{'Defense':<20} | {'Condition':<28} | {'Precision':<10} | {'Recall':<8} | {'F1':<8} | {'FPR':<8}")
    print("-" * 80)
    for r in results["table_rows"]:
        print(f"{r['defense']:<20} | {r['condition']:<28} | {r['precision']:<10.4f} | {r['recall']:<8.4f} | {r['f1']:<8.4f} | {r['fpr']:<8.4f}")
    print("-" * 80)

    print("\n" + "=" * 80)
    print("ADAPTATION GAIN METRIC")
    print("=" * 80)
    print(f"Formula : {results['formula']}")
    print(f"F1(Adaptive Defense, held-out, r30) : {results['f1_adaptive_held_out']:.4f}")
    print(f"F1(Baseline Defense, held-out)      : {results['f1_baseline_held_out']:.4f}")
    print(f"Adaptation Gain                     : {results['adaptation_gain']:+.4f}")
    print("=" * 80)

if __name__ == "__main__":
    main()

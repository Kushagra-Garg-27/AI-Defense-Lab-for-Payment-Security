# AEGIS LOOP — Experiments & Reproducibility

## 1. Experiment Overview

This directory documents experiment configurations, random seeds, benchmark results, and verification scripts for the AEGIS LOOP AI Defense Laboratory.

---

## 2. Core Experiment Matrix

| Experiment | Seed | Rounds | Adversarial Space | Primary Evaluation Objective | Verification Script |
|---|:---:|:---:|---|---|---|
| **Canonical Demo Mode (T24)** | `Seed 1` | 10 | 85 Trainable $\rightarrow$ 15 Held-Out | Proves the 8-scene adaptation narrative: Evasion at R4 $\rightarrow$ Retrain at R5 $\rightarrow$ Remediated Recatch at R8. | `scripts/verify_t24.py` |
| **Offline Evaluation Harness (T12)** | `Seed 42` | 30 | 85 Trainable + 100 Held-Out Samples | Computes the authoritative 5-row benchmark comparison matrix and Adaptation Gain ($\Delta F_1 = +0.0162$). | `scripts/run_evaluation_harness.py` |
| **Seed Divergence Benchmark (T25)** | `Seed 1` vs `Seed 2` | 10 | 85 Trainable | Proves genuine structural divergence across seeds while maintaining same-seed determinism. | `scripts/verify_t25.py` |

---

## 3. Running Reproducible Experiments

### 1. Execute Canonical Demo Benchmark
```bash
python scripts/seed_demo.py
```
*Expected Output:* Confirms the 8-scene narrative with 100% value-identical determinism and prints the 5-row evaluation summary.

### 2. Execute 30-Round Offline Evaluation Harness
```bash
python scripts/run_evaluation_harness.py
```
*Expected Output:*
- Baseline F1 on Held-Out: `0.9529`
- Adaptive F1 on Held-Out: `0.9637` to `0.9691`
- Adaptation Gain: `+0.0108` to `+0.0162` ($+1.08\%$ to $+1.62\%$)
- Legitimate FPR: `0.0000` ($0.0\%$)

### 3. Verify Determinism & Divergence
```bash
# Automated diff test verifying 100% deterministic repeatability
python scripts/verify_t24.py

# Automated test verifying distinct emergent behavior across seeds
python scripts/verify_t25.py
```

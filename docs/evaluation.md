# Detection Efficacy & Evaluation Methodology

## 1. Evaluation Objectives & Methodology

The evaluation framework of AEGIS LOOP provides an objective, leak-free benchmark comparing static fraud defenses against adaptive self-learning defenses.

The evaluation protocol measures three critical dimensions:
1. **Retention on Known Attacks:** Ensuring the defense does not suffer catastrophic forgetting on established attack vectors.
2. **Robustness to Evolved Attacks:** Measuring detection efficacy against the Red Team bandit's dynamically discovered evasion patterns.
3. **Generalization to Held-Out Attacks (Adaptation Gain):** Proving that the defense learns fundamental adversarial invariants and generalizes to previously unseen attack families without inflating False Positive Rates (FPR).

```
┌────────────────────────────────────────────────────────┐
│                   EVALUATION HARNESS                   │
│               (backend/app/harness.py)                 │
└───────────────────────────┬────────────────────────────┘
                            │
            ┌───────────────┴───────────────┐
            ▼                               ▼
┌────────────────────────┐      ┌────────────────────────┐
│    BASELINE DEFENSE    │      │    ADAPTIVE DEFENSE    │
│  Static Frozen Models  │      │  Retrained (Round 30)  │
└───────────┬────────────┘      └────────────┬───────────┘
            │                                │
            ├────────────────────────────────┤
            ▼                                ▼
┌────────────────────────────────────────────────────────┐
│             3-CONDITION EVALUATION MATRIX              │
│                                                        │
│  (a) Known Baseline Attacks                            │
│  (b) Evolved Adversary Strategies (Trainable Actions)  │
│  (c) Fresh Held-Out Attacks (15 Mimicry Actions)       │
└───────────────────────────┬────────────────────────────┘
                            ▼
┌────────────────────────────────────────────────────────┐
│               ADAPTATION GAIN METRIC                   │
│   ΔF1 = F1(Adaptive, Held-Out) - F1(Baseline, Held-Out)│
└────────────────────────────────────────────────────────┘
```

---

## 2. Mathematical Metric Definitions

Let True Positives ($TP$), False Positives ($FP$), False Negatives ($FN$), and True Negatives ($TN$) be evaluated where Positive represents an Attack transaction ($\text{Label} = 1$) and Negative represents a Legitimate transaction ($\text{Label} = 0$).

$$\text{Precision} = \frac{TP}{TP + FP}$$

$$\text{Recall (Detection Rate)} = \frac{TP}{TP + FN}$$

$$F_1\text{-Score} = 2 \cdot \frac{\text{Precision} \cdot \text{Recall}}{\text{Precision} + \text{Recall}}$$

$$\text{False Positive Rate (FPR)} = \frac{FP}{FP + TN}$$

$$\text{Evasion Rate} = 1 - \text{Detection Rate} = \frac{FN}{TP + FN}$$

### Adaptation Gain Formula
$$\text{Adaptation Gain } (\Delta F_1) = F_1\left(\text{Adaptive Defense}, \text{Held-Out Family}, \text{Round 30}\right) - F_1\left(\text{Baseline Defense}, \text{Held-Out Family}\right)$$

---

## 3. Authoritative Results-of-Record (Real Measured Data)

The following metrics reflect empirical results produced by the evaluation harness (`scripts/run_evaluation_harness.py` / `data/metrics_run_demo.json`):

### 5-Row Benchmark Evaluation Matrix

| Defense Tier | Evaluation Condition | Precision | Recall (Detection) | $F_1$-Score | False Positive Rate (FPR) |
|---|---|:---:|:---:|:---:|:---:|
| **Baseline (Static)** | Known attacks (Baseline) | $1.0000$ | $0.7825$ | $0.8780$ | $0.0000$ |
| **Baseline (Static)** | Held-Out family (Mimicry) | $1.0000$ | $0.9100$ | $0.9529$ | $0.0000$ |
| **Adaptive Defense** | Known attacks (Baseline) | $1.0000$ | $0.9978$ | $0.9989$ | $0.0000$ |
| **Adaptive Defense** | Evolved attacker strategies | $1.0000$ | $1.0000$ | $1.0000$ | $0.0000$ |
| **Adaptive Defense** | Held-Out family (Mimicry) | $1.0000$ | $0.9400$ | **$0.9691$** | $0.0000$ |

### Adaptation Gain Summary

| Metric | Measured Value | Analysis |
|---|:---:|---|
| **$F_1(\text{Baseline Defense, Held-Out})$** | $0.9529$ | Static baseline suffers 9.0% evasion on cardholder mimicry. |
| **$F_1(\text{Adaptive Defense, Held-Out})$** | $0.9691$ | Adaptive defense reduces mimicry evasion to 6.0%. |
| **Adaptation Gain ($\Delta F_1$)** | **$+0.0162$** ($+1.62\%$) | Verified out-of-distribution generalization boost. |
| **Legitimate FPR Degradation** | **$0.0000$** ($0.0\%$) | Zero false positives introduced on normal cardholder spend. |

---

## 4. Leakage Prevention & Scientific Rigor

1. **Temporal Train/Test Split:** Base models are trained on chronological pre-split data with no lookahead.
2. **Structural Action Separation:** The 15 held-out cardholder-mimicry actions are strictly barred from bandit exploration, orchestrator selection, and retraining datasets.
3. **Reproducible Test Seeds:** The offline evaluation harness utilizes fixed seeds (`seed=42`) over 100 fresh held-out transaction samples to ensure consistent, non-stochastic benchmark verification.

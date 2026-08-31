# Pillar 3: DEFENCE — Dual-Model Architecture & Adaptive Learning

## 1. Defensive Architecture Overview

AEGIS LOOP deploys a **dual-model composite defense** combining supervised gradient boosting with unsupervised deep learning. This ensures resilience against both known structural attack signatures and zero-day anomaly deviations.

```
Transaction Event
       │
       ▼
┌────────────────────────────────────────────────────────┐
│               FEATURE ENGINEERING PIPELINE             │
│   • amount_vs_median_ratio    • time_delta_vs_cadence  │
│   • mcc_match_top5            • device_seen_before     │
│   • rolling_24h_count         • rolling_24h_amount     │
└───────────┬────────────────────────────────┬───────────┘
            │ (6-dimensional feature vector) │
            ▼                                ▼
┌────────────────────────┐      ┌────────────────────────┐
│     SUPERVISED GBT     │      │      AUTOENCODER       │
│  Gradient-Boosted Tree │      │  PyTorch Bottleneck AE │
│ Known Fraud Classifier │      │  Reconstruction Loss   │
└───────────┬────────────┘      └────────────┬───────────┘
            │ gbt_score                      │ anomaly_score
            └───────────────┬────────────────┘
                            ▼
┌────────────────────────────────────────────────────────┐
│                 SCORE FUSION POLICY                    │
│      Final Score = 0.6 · GBT + 0.4 · Anomaly           │
└───────────────────────────┬────────────────────────────┘
                            ▼
┌────────────────────────────────────────────────────────┐
│                   DECISION TRIAGE                      │
│     Final < 0.40       0.40 ≤ Final < 0.75   Final ≥ 0.75
│        ALLOW                  REVIEW            BLOCK  │
└────────────────────────────────────────────────────────┘
```

---

## 2. Feature Engineering Pipeline (`backend/app/features.py`)

Every transaction is mapped to exactly 6 normalized features computed dynamically over historical transaction windows without temporal leakage:

1. `amount_vs_median_ratio`: Current transaction amount divided by cardholder's historical median spend ($\text{Amount} / \mu_{\text{spend}}$).
2. `time_delta_vs_median_cadence`: Elapsed time since previous cardholder transaction divided by historical mean inter-arrival gap ($\Delta t / \mu_{\text{gap}}$).
3. `mcc_match_top5`: Binary flag ($1 = \text{True}, 0 = \text{False}$) indicating whether the merchant category code is within the cardholder's top 5 usual MCCs.
4. `device_seen_before`: Binary flag ($1 = \text{True}, 0 = \text{False}$) indicating whether the device ID matches previously registered cardholder devices.
5. `rolling_24h_count`: Count of completed transactions by this cardholder within the preceding 24-hour rolling window.
6. `rolling_24h_amount`: Total cumulative spend by this cardholder within the preceding 24-hour rolling window.

---

## 3. Dual-Model Defense Stack

### 1. Supervised Gradient-Boosted Trees (`backend/app/defense.py`)
- **Algorithm:** Gradient Boosting Classifier (`HistGradientBoostingClassifier` / `XGBoost`).
- **Input:** 6-dimensional feature vector.
- **Output:** Calibrated fraud probability $P(\text{Fraud} \mid X) \in [0.0, 1.0]$.
- **Initial Training:** Trained once on the historical baseline dataset (80% chronological split). The baseline model artifact (`backend/models/baseline_gbt.joblib`) is frozen as the static benchmark.

### 2. Unsupervised PyTorch Autoencoder (`backend/app/anomaly.py`)
- **Architecture:** Feedforward bottleneck neural network (`Linear(6, 16) -> ReLU -> Linear(16, 4) -> ReLU -> Linear(4, 16) -> ReLU -> Linear(16, 6)`).
- **Input:** Standardized feature vector ($z$-score scaled).
- **Training Paradigm:** Trained **exclusively on legitimate cardholder spend**. It learns the manifold of normal spending behavior.
- **Anomaly Score:** Mean Squared Error (MSE) reconstruction loss normalized into $[0.0, 1.0]$:
  $$\text{Loss}_{\text{recon}} = \frac{1}{6} \sum_{i=1}^{6} \left(X_i - \hat{X}_i\right)^2$$
  $$\text{anomaly\_score} = 1 - \exp\left(-\frac{\text{Loss}_{\text{recon}}}{\tau}\right)$$

---

## 4. Decision Policy & Score Fusion (`backend/app/policy.py`)

The composite risk score is evaluated via fixed-constant policy rules:

$$\text{final\_score} = 0.6 \cdot \text{gbt\_score} + 0.4 \cdot \text{anomaly\_score}$$

| Score Range | Decision | Action Taken |
|---|---|---|
| $\text{final\_score} < 0.40$ | **ALLOW** | Frictionless straight-through processing. |
| $0.40 \le \text{final\_score} < 0.75$ | **REVIEW** | Flagged for step-up authentication / analyst investigation. |
| $\text{final\_score} \ge 0.75$ | **BLOCK** | Immediate transaction termination. |

---

## 5. Automated Adaptation & Retraining (`backend/app/retraining.py`)

When the orchestrator completes every 5th simulation round (e.g., Round 5, 10, 15...):
1. **Trigger Evaluation:** A `defense_update_triggers` event is logged.
2. **Dataset Composition:** The manager aggregates the base training set with all labeled adversarial transactions accumulated during the current run.
3. **Strict Leakage Prevention:** The system validates that no held-out action indices exist in the dataset:
   ```python
   assert not any(act in HELD_OUT_ACTIONS for act in training_actions)
   ```
4. **Full Model Retraining:** Retrains the GBT classifier and fine-tunes the Autoencoder on the augmented dataset.
5. **Model Versioning:** Serializes the new model version to disk (`backend/models/v_{run_id}_r{round}/`) and hot-swaps active in-memory models.
6. **Graceful Failover:** If retraining encounters an error or timeout, the previous active model version remains live, logging `model_version="failed"` without disrupting processing.

---

## 6. Dynamic Tree-Path Explainability (`GET /api/cases/{txn_id}`)

For deep forensic investigations (`backend/app/main.py`), the system provides dynamic tree attribution:
- Computes the exact contribution of each of the 6 features to the final GBT prediction.
- Surfaces relative feature importance percentages and direction of risk (e.g., $+0.42$ risk contribution from unrecognized device).

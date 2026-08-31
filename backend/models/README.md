# AEGIS LOOP — Model Artifacts & Versioning

## 1. Model Artifact Overview

This directory stores serialized model weights and runtime checkpoints for the AEGIS LOOP dual-model defense engine.

| Artifact File | Model Type | Framework | Description |
|---|---|---|---|
| `baseline_gbt.joblib` | Gradient-Boosted Trees | Scikit-Learn / XGBoost | Supervised binary classifier trained on historical baseline transactions (legitimate vs. known attacks). Remains frozen as the baseline benchmark. |
| `anomaly_ae.pt` | Bottleneck Autoencoder | PyTorch | Unsupervised neural network trained exclusively on legitimate cardholder spend distributions. Computes MSE reconstruction loss for zero-day anomaly detection. |
| `v_{run_id}_r{round}/` | Retrained Checkpoint Dir | Joblib + PyTorch | Dynamically created version directory containing updated `gbt.joblib` and `anomaly_ae.pt` models produced during simulation retraining checkpoints. |

---

## 2. Model Training & Generation

To train or retrain the static baseline models from scratch:

```bash
# 1. Train frozen Baseline GBT model (saves to backend/models/baseline_gbt.joblib)
python scripts/train_baseline_gbt.py

# 2. Train frozen Baseline Autoencoder model (saves to backend/models/anomaly_ae.pt)
python scripts/train_anomaly_ae.py
```

---

## 3. Dynamic Model Versioning & Loading

1. **In-Memory Hot-Swapping:** During a simulation run, the `RetrainingManager` (`backend/app/retraining.py`) executes full retraining every 5 rounds on base data + accumulated adversarial examples.
2. **Version Directory Isolation:** Retrained model checkpoints are stored in isolated sub-directories named `v_{run_id}_r{round}/`.
3. **Graceful Failover:** If a retraining job fails validation or encounters an error, the previous active model version remains active in memory, ensuring uninterrupted scoring.
4. **Git Inclusion:** The core baseline models (`baseline_gbt.joblib`, `anomaly_ae.pt`) are tracked in Git so the repository is immediately functional upon cloning without requiring pre-training steps. Dynamic per-run checkpoints are excluded via `.gitignore`.

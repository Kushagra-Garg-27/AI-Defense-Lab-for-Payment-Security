# AEGIS LOOP — AI Defense Lab for Payment Security

[![Backend Tests](https://img.shields.io/badge/Backend%20Tests-45%2F45%20Passed-emerald.svg)](backend/tests/)
[![TypeScript](https://img.shields.io/badge/TypeScript-Strict%20Zero--Error-blue.svg)](frontend/)
[![Architecture](https://img.shields.io/badge/Architecture-Closed--Loop%20Adaptive%20ML-purple.svg)](AEGIS_LOOP_Architecture_Blueprint.md)
[![License](https://img.shields.io/badge/License-MIT%20%2F%20Research-slate.svg)](#license)

> **Aegis Loop** is an interactive, closed-loop AI defense laboratory for payment security. It demonstrates how machine learning defenses evolve when under continuous exploration by an adaptive, reinforcement-learning Red Team adversary.

---

## 1. Executive Summary & Problem Statement

Modern payment fraud detection models operate in an adversarial environment. Static machine learning classifiers degrade as sophisticated threat actors probe decision boundaries, discover blind spots (e.g., micro-amount drift, merchant rotation, velocity spoofing), and exploit evasion patterns.

**Aegis Loop** models this closed-loop dynamic:
1. **Adversary Probing:** A contextual $\epsilon$-greedy Red Team bandit systematically explores transaction parameter spaces (amount variance, time interval multipliers, merchant category rotations, device fingerprint permutations).
2. **Dual-Model Defense:** A composite fraud scoring ensemble combines supervised Gradient-Boosted Trees (`XGBoost`) with an unsupervised PyTorch Autoencoder reconstruction error anomaly detector.
3. **Automated Adaptation:** When evasion patterns or accumulated false negatives are confirmed, the system triggers automated retraining checkpoints that incorporate hard adversarial examples into model weights.
4. **Generalization Verification:** An offline evaluation harness evaluates whether newly adapted models genuinely generalize to previously unseen, held-out attack families without overfitting or degrading false-positive rates on normal cardholder spend.

---

## 2. System Architecture

```
                    ┌────────────────────────────────────────────────────────┐
                    │                 CLOSED-LOOP ADAPTIVE LAB               │
                    └────────────────────────────────────────────────────────┘

    ┌────────────────────────┐                             ┌────────────────────────┐
    │   RED TEAM ADVERSARY   │  ── (Perturbed Txns) ────►  │   DUAL-MODEL DEFENSE   │
    │   Contextual Bandit    │                             │  GBT + PyTorch AE      │
    │   100 Action Vectors   │  ◄── (Reward Feedback) ───  │  Score Ensemble        │
    └────────────────────────┘                             └───────────┬────────────┘
                ▲                                                      │
                │                                                      ▼
    ┌───────────┴────────────┐                             ┌────────────────────────┐
    │    POLICY UPDATES      │                             │   TRIAGE & DECISION    │
    │  Q(s, a) Exploitation  │                             │  ALLOW / REVIEW / BLOCK│
    │  Decay Epsilon Greedy  │                             └───────────┬────────────┘
    └────────────────────────┘                                         │
                                                                       ▼
    ┌────────────────────────┐                             ┌────────────────────────┐
    │ OFFLINE HARNESS (T12)  │                             │ RETRAINING CYCLE (T11) │
    │ 5-Condition Matrix     │  ◄── (New Model Checkpoint) │ DefenseUpdate Trigger  │
    │ Held-Out Eval Gain     │                             │ Incremental Retrain    │
    └────────────────────────┘                             └────────────────────────┘
```

### Core Components

- **Feature Engineering Engine (`backend/app/features.py`):** Computes rolling cardholder historical velocity (1h/24h transaction counts, rolling spend deviations, merchant MCC risk weights, and device mismatch indicators).
- **Supervised GBT Classifier (`backend/app/defense.py`):** Predicts structural fraud probabilities based on labeled transaction history.
- **Unsupervised Autoencoder (`backend/app/anomaly.py`):** PyTorch bottleneck neural network computing MSE reconstruction loss against baseline normal cardholder spend distributions.
- **Contextual Red-Team Bandit (`backend/app/bandit.py`):** Reinforcement learning agent that tracks state-action values $Q(s, a)$ and updates attack policy based on evasion success ($+1.0$ reward on evasion, $0.0$ on block).
- **Closed-Loop Orchestrator (`backend/app/orchestrator.py`):** Drives multi-round adversarial simulation loops, records transaction telemetry to SQLite, and triggers retraining callbacks.
- **Resilient API Layer (`backend/app/main.py`, `backend/app/cache.py`):** FastAPI asynchronous endpoints with tiered in-memory response caching and degradation fallbacks.

---

## 3. Workspaces & Five-Screen Intelligence Console

The frontend provides an enterprise dark/light intelligence console with 5 core workspaces plus a dedicated parameter experimentation laboratory:

| Workspace | Description | Key Capabilities |
|---|---|---|
| **01 Executive Overview** | High-level operations cockpit | 5-step closed-loop lifecycle workflow, live F1 trajectory curve, Adaptation Gain headline metric, and model version ledger. |
| **02 Attack Lab** | Live adversarial simulation monitor | Real-time event streaming table with GBT, AE anomaly, and composite risk breakdown per cycle. |
| **03 Defense Center** | Model health & retraining control | Model version history, drift monitoring, trigger thresholds, and 5-condition evaluation matrix. |
| **04 Case Investigation** | Deep transaction forensic inspection | 6-feature attribution drilldown, device intelligence, merchant MCC risk indicators, and human review decision buttons. |
| **05 Evaluation & Metrics** | Authoritative Results-of-Record | 5-row benchmark comparison matrix and literal Adaptation Gain mathematical formula ($\Delta F_1$). |
| **06 Experiment Mode** | User parameter exploration | Standalone simulation sandbox allowing custom rounds ($10$–$50$), random seeds, and attack families with persistent non-judged labeling. |

---

## 4. Demo Mode vs. Experiment Mode

- **Demo Mode (`scripts/seed_demo.py`):**
  - Uses locked `Seed 1` to produce the canonical 8-scene adaptation narrative:
    $$\text{R4 A78 ALLOW (Evasion)} \longrightarrow \text{R5 DefenseUpdate (Retrain)} \longrightarrow \mathbf{R8\text{ A78 BLOCK (Recatch)}}$$
  - Fully deterministic, isolated against `data/aegis_demo.db`, and completes in $\approx 3\text{–}5$ seconds.
- **Experiment Mode (`POST /api/runs`, `mode: "experiment"`):**
  - Allows dynamic customization of simulation rounds, seed, and action space.
  - Distinct seeds produce genuinely divergent adversarial trajectories while maintaining same-seed determinism.
  - Prominently displays `NOT THE JUDGED WALKTHROUGH` across the UI.

---

## 5. Technology Stack

- **Backend:** Python 3.12+, FastAPI, Uvicorn, SQLite, PyTorch, XGBoost, Scikit-Learn, Pandas, NumPy, Pydantic v2.
- **Frontend:** React 19, TypeScript, Vite, Vanilla CSS Design System ("AEGIS LOOP Light Enterprise Intelligence").
- **Testing & Verification:** Pytest, Playwright MCP, Custom Determinism & Seed Divergence Harnesses.

---

## 6. Quickstart & Local Installation

### Prerequisites
- Python 3.12+
- Node.js 20 LTS+ and npm

### 1. Clone & Setup Backend
```bash
# Create and activate virtual environment
python -m venv .venv

# Windows
.\.venv\Scripts\Activate.ps1
# macOS / Linux
source .venv/bin/activate

# Install dependencies
pip install -r backend/requirements.txt

# Start backend server
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

### 2. Setup Frontend
```bash
cd frontend
npm install
npm run dev
```
Open **`http://localhost:5173`** in your browser.

---

## 7. Verification & Test Suite

Run the full verification suite from the repository root:

```bash
# 1. Run all backend unit & API tests (45 tests)
pytest backend/tests

# 2. Run T24 Demo Mode deterministic verification
python scripts/verify_t24.py

# 3. Run T25 Experiment Mode seed divergence verification
python scripts/verify_t25.py

# 4. Run frontend TypeScript & production build check
cd frontend && npm run build
```

---

## 8. Disclaimer & Research Context

This repository represents a self-contained, synthetic research simulation laboratory for evaluating adaptive machine learning concepts in transaction security. All cardholder profiles, merchant identifiers, and transaction records are synthetically generated for benchmark evaluation.

---

## 9. License

MIT License — Developed for research and educational purposes.

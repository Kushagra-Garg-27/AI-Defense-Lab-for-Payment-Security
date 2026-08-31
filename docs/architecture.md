# AEGIS LOOP — System Architecture & Technical Blueprint

## 1. Executive Architecture Overview

**AEGIS LOOP** is a closed-loop AI defense laboratory for payment security developed for the **Mastercard Innovation Challenge 2026**. It unifies threat intelligence, synthetic payment simulation, dual-model machine learning defense, automated adaptation, and offline generalization evaluation into a single, cohesive research platform.

```
                    ┌────────────────────────────────────────────────────────┐
                    │                 CLOSED-LOOP ADAPTIVE LAB               │
                    └────────────────────────────────────────────────────────┘

    ┌────────────────────────┐                             ┌────────────────────────┐
    │  ATTACK INTELLIGENCE   │                             │   DUAL-MODEL DEFENSE   │
    │  Observed / Forecast   │                             │  GBT + PyTorch AE      │
    │  100 Action Vectors    │                             │  Score Ensemble        │
    └───────────┬────────────┘                             └───────────┬────────────┘
                │ (Attack Profiles)                                    │
                ▼                                                      │
    ┌────────────────────────┐                             ┌───────────┴────────────┐
    │   SIMULATION ENGINE    │  ── (Synthetic Txns) ─────► │   TRIAGE & DECISION    │
    │   3D Digital Twin      │                             │  ALLOW / REVIEW / BLOCK│
    │   Poisson / Gaussian   │  ◄── (Reward Feedback) ──── └───────────┬────────────┘
    └────────────────────────┘                                         │
                ▲                                                      │
                │ (Q-value updates)                                    ▼
    ┌───────────┴────────────┐                             ┌────────────────────────┐
    │   RED TEAM BANDIT      │                             │ RETRAINING CYCLE (T11) │
    │   ε-Greedy Exploration │                             │ Trigger Every 5 Rounds │
    │   85 Trainable Actions │                             │ Hard Negative Learning │
    └────────────────────────┘                             └───────────┬────────────┘
                                                                       │ (New Version)
                                                                       ▼
    ┌───────────────────────────────────────────────────────────────────────────────┐
    │                      OFFLINE EVALUATION HARNESS (T12)                         │
    │         5-Condition Benchmark Matrix  •  Held-Out Generalization              │
    │   Adaptation Gain = F1(Adaptive, Held-Out, r30) - F1(Baseline, Held-Out)      │
    └───────────────────────────────────────────────────────────────────────────────┘
```

> **Architectural Foundation:**  
> The existing AEGIS adaptive simulation and ML engine is the technical foundation of the platform. The new product layers extend it with threat intelligence, persistent laboratories, attack profiles, simulation workflows, and defensive engineering workflows.

---

## 2. In-Process System Design

AEGIS LOOP is intentionally designed as an **in-process, high-performance architecture** rather than a fragmented microservices cluster. This guarantees zero-network-overhead simulation rounds, sub-2ms transaction scoring, and 100% deterministic reproducibility across experiment runs.

| Layer | Implementation | Key Responsibilities |
|---|---|---|
| **API & Orchestration Layer** | FastAPI (`backend/app/main.py`, `backend/app/orchestrator.py`) | Async REST API, run lifecycle management, background task dispatch, cursor pagination, and response caching. |
| **Synthetic Environment** | Python (`backend/app/engine.py`) | Entity generation (200 cardholders, 40 merchants), Poisson inter-arrival generator, Gaussian spend variance, 100-action parameter space, and strict held-out partition isolation. |
| **Feature Engineering** | Pure Python / NumPy (`backend/app/features.py`) | Real-time computation of 6 rolling historical features without temporal leakage. |
| **Defensive ML Stack** | XGBoost / Scikit-Learn (`backend/app/defense.py`) & PyTorch (`backend/app/anomaly.py`) | Supervised Gradient-Boosted Trees for known structural fraud; Unsupervised Bottleneck Autoencoder for reconstruction error anomaly detection. |
| **Decision Policy** | Pure Python (`backend/app/policy.py`) | Fixed-constant score fusion: $\text{Final Score} = 0.6 \cdot \text{GBT} + 0.4 \cdot \text{Anomaly}$; discrete tri-state triage (ALLOW / REVIEW / BLOCK). |
| **Adversary Engine** | Reinforcement Learning (`backend/app/bandit.py`) | Contextual $\epsilon$-greedy multi-armed bandit over 85 trainable actions tracking $Q(s, a)$ values with $+1.0$ evasion reward. |
| **Adaptive Retraining** | Scikit-Learn + PyTorch (`backend/app/retraining.py`) | Automated full retraining every 5 rounds on base data + accumulated adversarial examples; assert-enforced held-out leakage prevention. |
| **Evaluation Harness** | Standalone Batch Job (`backend/app/harness.py`) | 5-row benchmark comparison matrix and mathematical Adaptation Gain verification across 30 rounds. |
| **Persistence Substrate** | SQLite (`data/aegis.db`, 9 normalized tables) | ACID-compliant relational persistence for entities, transactions, runs, and the 5 event tables. |
| **Intelligence Console** | React 19, TypeScript, Vite (`frontend/`) | Enterprise dark/light dashboard, Three.js 3D payment digital twin, real-time event streaming table, 6-feature forensic case drilldown, and evaluation matrix. |

---

## 3. SQLite Database Schema (9 Normalized Tables)

All simulation state and telemetry are stored in an ACID-compliant, single-file SQLite database. Every action taken during a simulation is persisted as an immutable event row:

```mermaid
erDiagram
    USERS ||--o{ TRANSACTIONS : executes
    MERCHANTS ||--o{ TRANSACTIONS : processes
    RUNS ||--o{ ATTACK_ATTEMPTS : contains
    TRANSACTIONS ||--o{ ATTACK_ATTEMPTS : targets
    ATTACK_ATTEMPTS ||--|| DETECTION_RESULTS : evaluated_by
    ATTACK_ATTEMPTS ||--|| ATTACKER_UPDATES : updates_bandit
    RUNS ||--o{ DEFENSE_UPDATE_TRIGGERS : triggers
    RUNS ||--o{ DEFENSE_UPDATES : creates
```

### Table Definitions

1. `users`: Synthetic cardholder profiles (ID, archetype, median spend, spend variance, mean inter-arrival gap, top 5 MCCs, primary device).
2. `merchants`: Merchant registry (ID, merchant name, category MCC, risk weight).
3. `transactions`: Full transaction ledger (ID, user_id, merchant_id, device_id, amount, timestamp, is_legitimate, attack_family).
4. `runs`: Simulation run sessions (run_id, mode, attack_family, num_rounds, seed, status, current_round, created_at).
5. `attack_attempts`: Adversarial attempts (id, run_id, round, transaction_id, action_id, action_params_json, timestamp).
6. `detection_results`: Model scores per attempt (id, attempt_id, gbt_score, anomaly_score, final_score, decision, ground_truth_label).
7. `attacker_updates`: Bandit learning telemetry (id, attempt_id, action_id, reward, updated_q_value, epsilon).
8. `defense_update_triggers`: Retraining triggers (id, run_id, round, trigger_reason, model_version_before).
9. `defense_updates`: Retrained model checkpoints (id, run_id, round, model_version, precision, recall, f1, metric_delta, timestamp).

---

## 4. End-to-End Execution Sequence

```mermaid
sequenceDiagram
    autonumber
    participant FE as Frontend UI (React + Three.js)
    participant API as FastAPI Backend
    participant ORCH as Simulation Orchestrator
    participant BANDIT as Red Team Bandit
    participant ENV as Mutation Engine
    participant FEAT as Feature Pipeline
    participant DUAL as Dual Defense (GBT + AE)
    participant POL as Decision Policy
    participant DB as SQLite (9 Tables)
    participant RETRAIN as Retraining Manager

    FE->>API: POST /api/runs (mode, attack_family, num_rounds, seed)
    API->>DB: INSERT INTO runs (status="running")
    API->>ORCH: Start in-process simulation loop
    
    loop Each Simulation Round (1..N)
        ORCH->>BANDIT: Select adversarial action vector
        BANDIT->>ENV: generate_transaction(user, action_params)
        ENV->>DB: INSERT INTO transactions & attack_attempts
        ORCH->>FEAT: Compute 6 rolling historical features
        FEAT->>DUAL: Evaluate GBT (supervised) & AE (unsupervised)
        DUAL-->>POL: Return gbt_score & anomaly_score
        POL->>POL: Compute final_score = 0.6·gbt + 0.4·ae
        POL->>DB: INSERT INTO detection_results (ALLOW/REVIEW/BLOCK)
        POL-->>BANDIT: Evasion reward (1.0 if not blocked, 0.0 if blocked)
        BANDIT->>BANDIT: Update Q(s,a) & decay epsilon
        BANDIT->>DB: INSERT INTO attacker_updates
        
        opt Round % 5 == 0 (Retraining Checkpoint)
            ORCH->>DB: INSERT INTO defense_update_triggers
            ORCH->>RETRAIN: Trigger full retraining
            RETRAIN->>DB: Read base data + accumulated hard negatives
            RETRAIN->>RETRAIN: Train new GBT + AE, verify zero held-out leakage
            RETRAIN->>DB: INSERT INTO defense_updates (model_version)
            RETRAIN--)DUAL: Hot-swap active defense models in-memory
        end
    end

    FE->>API: GET /api/runs/{id}/events?since={cursor} (500ms poll)
    API->>DB: Read new event rows
    API-->>FE: Stream updated events & 3D telemetry
```

---

## 5. Failure-Handling Fallbacks & Reliability (T17)

AEGIS LOOP implements industrial-grade failure resilience across all layers:
- **Resilient SQLite Failover:** In-memory caching (`backend/app/cache.py`) serves last-known-good responses if the SQLite database file experiences concurrent lock contention.
- **Model Checkpoint Isolation:** Model artifacts are versioned in `backend/models/{version}/`. If a retraining cycle fails or encounters validation errors, the orchestrator preserves the existing active model version without interrupting the live simulation.
- **Strict Leakage Prevention Asserts:** Both the retraining manager and evaluation harness execute hard runtime assertions verifying that zero `HELD_OUT_ACTIONS` indices contaminate training datasets.

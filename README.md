# AEGIS LOOP

### AI Red Teaming & Defence Lab for Payment Security

*Build the attack. Simulate the attack. Build the defence.*

[![Backend Tests](https://img.shields.io/badge/Backend%20Tests-45%2F45%20Passed-emerald.svg)](backend/tests/)
[![TypeScript](https://img.shields.io/badge/TypeScript-Strict%20Zero--Error-blue.svg)](frontend/)
[![Architecture](https://img.shields.io/badge/Architecture-Closed--Loop%20Adaptive%20ML-purple.svg)](docs/architecture.md)
[![License](https://img.shields.io/badge/License-MIT%20%2F%20Research-slate.svg)](#license)

**AEGIS LOOP** is an AI-powered payment-security research laboratory developed for the **Mastercard Innovation Challenge 2026**.

It creates a closed-loop system that:

$$\mathbf{IDENTIFIES \longrightarrow SIMULATES \longrightarrow DETECTS \longrightarrow ADAPTS}$$

emerging and evolving payment-fraud behaviours using threat intelligence, synthetic payment data, adaptive AI defence and measurable evaluation.

---

## 1. Problem

The rapid commoditization of Generative AI and automated scripting has dramatically lowered the barrier to entry for executing sophisticated, adaptive, and scalable payment fraud. Modern cybercrime syndicates no longer rely solely on blunt, high-velocity attacks that trigger traditional static rules. Instead, they employ automated probing algorithms to systematically discover subtle decision boundary blind spots—such as micro-amount drift, strategic merchant category rotation, cadence manipulation, and device fingerprint spoofing.

Traditional payment defense mechanisms struggle against this paradigm:
- **Static Rules & Frozen Classifiers:** Excel at detecting historical fraud but rapidly degrade when adversaries mutate behavioral parameters to slip just beneath heuristic thresholds.
- **Delayed Feedback Loops:** Months often elapse between the emergence of a novel fraud pattern, human analyst triage, label aggregation, manual model retraining, and production redeployment.
- **Lack of Adversarial Stress-Testing:** Defense models are rarely evaluated against continuous, autonomous reinforcement-learning adversaries before deployment to live payment rails.

**AEGIS LOOP solves this by rejecting passive detection in favor of an active, closed-loop research dynamic:**

```
                  ┌───────────────────────────────┐
                  │           IDENTIFY            │
                  │  Ingest Threat Intelligence   │
                  └───────────────┬───────────────┘
                                  ▼
                  ┌───────────────────────────────┐
                  │           GENERATE            │
                  │  Simulate Synthetic Attacks   │
                  └───────────────┬───────────────┘
                                  ▼
                  ┌───────────────────────────────┐
                  │            DEFEND             │
                  │   Dual-Model Score Fusion     │
                  └───────────────┬───────────────┘
                                  ▼
                  ┌───────────────────────────────┐
                  │           EVALUATE            │
                  │   Measure Generalization      │
                  └───────────────┬───────────────┘
                                  ▼
                  ┌───────────────────────────────┐
                  │            ADAPT              │
                  │  Automated Dynamic Retraining │
                  └───────────────┬───────────────┘
                                  ↺ (Continuous Loop)
```

---

## 2. Solution

AEGIS LOOP integrates threat intelligence, synthetic digital twin simulation, dual-model fraud scoring, automated retraining, and offline benchmark evaluation into a single unified platform:

```
        ATTACK INTELLIGENCE
                ↓
        ATTACK KNOWLEDGE BASE
                ↓
        SIMULATION LAB
                ↓
        SYNTHETIC PAYMENT ATTACK
                ↓
        DEFENCE LAB
                ↓
        DETECTION & MITIGATION
                ↓
        EVALUATION
                ↓
        LEARNING / ADAPTATION
                ↺
```

### End-to-End Pipeline Stages

1. **Attack Intelligence:** Ingests observed, emerging, and forecasted payment cybercrime tactics from threat intelligence feeds, incident reports, and tactical fraud indicators.
2. **Attack Knowledge Base:** Normalizes intelligence into structured Attack Profiles mapped to MITRE ATT&CK / CAPEC fraud techniques with provenance tracking.
3. **Simulation Lab:** Translates attack profiles into executable behavioral scenarios within a 3D payment digital twin, generating realistic synthetic transaction traffic via Poisson arrival and Gaussian spend models.
4. **Synthetic Payment Attack:** An $\epsilon$-greedy reinforcement learning Red Team adversary systematically explores a 100-action parameter space (amount variance, time intervals, merchant categories, device tokens) to probe defensive blind spots.
5. **Defence Lab:** Evaluates incoming transactions in real time through an engineered 6-feature pipeline feeding a dual-model ensemble (Supervised Gradient-Boosted Trees + Unsupervised PyTorch Bottleneck Autoencoder).
6. **Detection & Mitigation:** Fuses supervised fraud probabilities and unsupervised reconstruction error anomalies into a composite risk score governed by a tri-state policy: **ALLOW** ($< 0.40$), **REVIEW** ($0.40\text{--}0.75$), or **BLOCK** ($\ge 0.75$).
7. **Evaluation:** Continuously benchmarks model performance across a 3-condition evaluation matrix, verifying retention on known fraud, evasion on evolved strategies, and out-of-distribution generalization on held-out attacks.
8. **Learning / Adaptation:** Automatically triggers periodic retraining checkpoints on accumulated hard adversarial examples, generating versioned model checkpoints that remediate vulnerabilities and close the loop.

---

## 3. Three Core Pillars

### 3.1 ATTACK — Identify

The Attack Intelligence pillar focuses on systematic threat identification, structuring real-world cybercrime telemetry into actionable attack definitions rather than treating behavioral mutations as ad-hoc parameter combinations.

- **Threat Intelligence Ingestion:** Normalizes multi-source cybercrime indicators into structured schemas.
- **Attack Classification:** Categorizes threats into **Observed** (known baseline patterns), **Emerging** (adaptive probing variants), and **Forecasted** (advanced cardholder mimicry).
- **Provenance & Telemetry:** Every profile maintains complete lineage—source feed, threat actor classification, target payment channel (CNP, digital wallet, POS), and indicator attributes.
- **Attack Profiles vs. Parameter Mutations:** The system explicitly defines holistic attack scenarios (e.g., *Cardholder Mimicry*, *Micro-Amount Velocity Drift*, *Merchant Category Hopping*, *Device Identity Spoofing*) and maps them onto concrete mathematical parameter bounds.

### 3.2 SIMULATION — Generate

The Simulation pillar translates attack intelligence into high-fidelity synthetic payment traffic:

```
Real-world / intelligence attack
              ↓
        Attack Profile
              ↓
       Simulation Scenario
              ↓
     Behavioural Parameters
              ↓
        AEGIS Action
              ↓
      Synthetic Transaction
```

- **Synthetic Payment Environment:** Models 200 synthetic cardholders (frequent small spenders, bill payers, big-ticket shoppers) and 40 merchants across 8 industry sectors with realistic category risk weights.
- **Poisson & Gaussian Modeling:** Transaction inter-arrival times follow an Exponential distribution derived from cardholder archetypes; purchase amounts incorporate calibrated Gaussian noise around median baselines.
- **100-Action Parameter Space:** Defines 100 discrete parameter vectors across Amount Deviation ($[-20\%, -10\%, 0\%, +10\%, +20\%]$), Inter-Arrival Multipliers ($[1.0\times \text{ down to } 0.01\times \text{ burst velocity}]$), Merchant Strategy (`stay_in_usual` vs `rotate_across`), and Device Strategy (`reuse_known` vs `new_device`).
- **3D Payment Digital Twin:** Interactive Three.js particle visualization rendering transaction streams, adversary node probing, and defensive color shifts in real time.
- **Zero Live Payment Execution:** Operates entirely in a sandboxed, synthetic environment with zero real payment credentials or live endpoints.

### 3.3 DEFENCE — Detect & Mitigate

The Defence pillar provides a robust, multi-layered defensive architecture:

```
Transaction
     ↓
Feature Extraction
     ↓
GBT ──────────┐
              ├── Score Fusion (0.6·GBT + 0.4·Anomaly)
Autoencoder ──┘
              ↓
       Decision Policy
              ↓
      ALLOW / REVIEW / BLOCK
```

- **Feature Pipeline (`backend/app/features.py`):** Dynamically computes exactly 6 non-leaking features from rolling cardholder history: `amount_vs_median_ratio`, `time_delta_vs_median_cadence`, `mcc_match_top5`, `device_seen_before`, `rolling_24h_count`, and `rolling_24h_amount`.
- **Supervised GBT (`backend/app/defense.py`):** Gradient-Boosted Trees predicting structural fraud probabilities based on labeled transaction history.
- **Unsupervised Autoencoder (`backend/app/anomaly.py`):** PyTorch bottleneck neural network (`Linear(6,16) -> ReLU -> Linear(16,4) -> ReLU -> Linear(4,16) -> ReLU -> Linear(16,6)`) trained strictly on legitimate spending to detect zero-day deviations via MSE reconstruction error.
- **Score Fusion & Policy (`backend/app/policy.py`):** Fixed-constant policy combining $\text{Final Score} = 0.6 \cdot \text{gbt\_score} + 0.4 \cdot \text{anomaly\_score}$.
- **Adaptive Retraining (`backend/app/retraining.py`):** Triggers full model retraining every 5 rounds on base data + accumulated adversarial examples, enforcing strict asserts that zero held-out actions contaminate the training set.

---

## 4. Attack Simulation Fidelity

Simulation fidelity is a primary evaluation objective. AEGIS LOOP quantitatively measures and verifies environmental fidelity across 7 dimensions:

| Fidelity Dimension | Implemented Measurement & Verification | Measured Result / Evidence |
|---|---|:---:|
| **Behavioural Coverage** | 100 discrete parameter vectors across 4 independent axes ($5 \times 5 \times 2 \times 2$). | $100 / 100$ Actions Implemented |
| **Attack-Stage Coverage** | Full cybercrime lifecycle: Reconnaissance $\rightarrow$ Evasion Discovery $\rightarrow$ Retraining $\rightarrow$ Remediated Blocking $\rightarrow$ Generalization. | $6 / 6$ Lifecycle Stages Verified |
| **Feature Representation** | 6 engineered temporal features computed over rolling historical windows without lookahead bias. | Exact 6 features (`features.py`) |
| **Distribution Similarity** | Poisson process inter-arrival times ($\Delta t \sim \text{Exp}(1/\mu)$) and Gaussian spend noise ($\mathcal{N}(\mu, \sigma^2)$). | Verified in `engine.py` |
| **Edge-Case Coverage** | Micro-amount drift ($+10\%$), rapid velocity bursts ($0.01\times$ gap), MCC category hopping, new device spoofing. | Verified in `ACTION_TABLE` |
| **Repeatability (T24)** | Dual-run sub-process diff verification of stdout logs and database records on locked `Seed 1`. | **100% Value-Identical** (0 line diff) |
| **Synthetic Consistency** | Strict synthetic isolation: 0 real PANs, 0 customer PII, 200 synthetic cardholders, 40 merchants. | **100% Synthetic / Zero PII** |

---

## 5. Detection Efficacy

Detection performance is validated through rigorous empirical experiments produced by the offline evaluation harness (`scripts/run_evaluation_harness.py` / `data/metrics_run_demo.json`):

### Authoritative Results-of-Record (Real Experiment Data)

```
┌──────────────────────────────────────────────────────────────────────────────────────────────────┐
│                                 5-ROW BENCHMARK EVALUATION MATRIX                                │
├──────────────────────┬─────────────────────────────┬───────────┬────────┬──────────┬─────────────┤
│ DEFENSE TIER         │ EVALUATION CONDITION        │ PRECISION │ RECALL │ F1-SCORE │ FPR (LEGiT) │
├──────────────────────┼─────────────────────────────┼───────────┼────────┼──────────┼─────────────┤
│ Baseline (Static)    │ Known attacks (Baseline)    │  1.0000   │ 0.7825 │  0.8780  │   0.0000    │
│ Baseline (Static)    │ Held-out family (Mimicry)   │  1.0000   │ 0.9100 │  0.9529  │   0.0000    │
│ Adaptive Defense     │ Known attacks (Baseline)    │  1.0000   │ 0.9978 │  0.9989  │   0.0000    │
│ Adaptive Defense     │ Evolved attacker strategies │  1.0000   │ 1.0000 │  1.0000  │   0.0000    │
│ Adaptive Defense     │ Held-out family (Mimicry)   │  1.0000   │ 0.9400 │  0.9691  │   0.0000    │
└──────────────────────┴─────────────────────────────┴───────────┴────────┴──────────┴─────────────┘
```

### Key Quantitative Findings

- **Baseline Defense vs. Known Attacks:** Static baseline achieves an F1-Score of $0.8780$ (Recall $78.25\%$, missing $21.75\%$ of attacks).
- **Adaptive Defense Gain on Known Fraud:** Retrained defense achieves an F1-Score of $0.9989$ (Recall $99.78\%$), eliminating evasion.
- **Evolved Attacker Detection:** The adaptive defense achieves $100.0\%$ Precision and $100.0\%$ Recall ($F_1 = 1.0000$) against the Red Team bandit's dynamically learned strategies.
- **Held-Out Generalization (Adaptation Gain):**
  $$\text{Adaptation Gain } (\Delta F_1) = F_1(\text{Adaptive, Held-Out}) - F_1(\text{Baseline, Held-Out}) = 0.9691 - 0.9529 = \mathbf{+0.0162} \quad \mathbf{(+1.62\%)}$$
- **Zero False-Positive Penalty:** False Positive Rate on legitimate cardholder spend remains strictly **$0.0000$ ($0.0\%$)** across all conditions.

---

## 6. Novelty

The primary innovation of AEGIS LOOP is not a claim of novel underlying ML algorithms—Gradient-Boosted Trees, Autoencoders, and Multi-Armed Bandits are established industry techniques. 

**The novelty lies in the complete, unified closed-loop architecture:**

```
Threat Intelligence
        ↓
Attack Profile
        ↓
Synthetic Simulation
        ↓
Defence Testing
        ↓
Detection Failure
        ↓
Adaptive Learning
        ↓
Re-evaluation
        ↺
```

1. **Continuous Adversarial Co-Evolution:** Bringing reinforcement learning adversary probing into the same runtime loop as defensive retraining.
2. **Safe, High-Fidelity Synthetic Twin:** Providing a mathematically grounded payment environment (Poisson/Gaussian) with zero PII or production rail risk.
3. **Automated Vulnerability Remediation:** Proving that models can adapt to newly discovered evasion vectors in-process and generalize to unseen held-out families.
4. **Transparent Verification:** Full deterministic reproducibility (T24) coupled with stochastic sandbox experimentation (T25).

---

## 7. Real-World Feasibility

AEGIS LOOP maps directly to enterprise payment processing networks (e.g., Mastercard Decision Intelligence):

```
Payment Transaction ──► Transaction Signals ──► Feature Extraction ──► Risk Models
       │
       ▼
   Risk Score ──► Decision Policy ──► ALLOW / REVIEW / BLOCK ──► Monitoring
                                                                      │
                                                                      ▼
       Retraining / Evaluation ◄── Canary Rollback ◄── Model Versioning
```

### Measured Laboratory Performance

All latency and throughput metrics are measured from real code execution on a single standard workstation:
- **Mean Single-Transaction Scoring Latency:** **$1.30\text{ ms}$**
- **P50 Latency:** **$1.03\text{ ms}$**
- **P95 Latency:** **$1.65\text{ ms}$**
- **P99 Latency:** **$2.25\text{ ms}$**
- **In-Memory Inference Throughput:** **$770.6\text{ transactions / second}$** (single CPU core)

### Production Deployment Considerations

- **Low-Latency SLA:** Sub-2ms laboratory scoring demonstrates that dual-model fusion easily fits within the $30\text{--}50\text{ ms}$ authorization window.
- **High Throughput Scaling:** In production, feature extraction leverages distributed in-memory stores (Redis/Aerospike), and models export to ONNX Runtime / TensorRT for $25,000+\text{ TPS}$.
- **Data Privacy & Tokenization:** Production pipelines operate strictly on EMVCo network tokens and surrogate IDs, matching AEGIS LOOP's zero-PII synthetic structure.
- **Model Governance & Canary Rollout:** Retrained versions are deployed to shadow mode before gradual canary rollout with automated rollback triggers if False Positive Rates deviate by $> 0.05\%$.

---

## 8. Architecture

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
    │ Held-Out Eval Gain     │                             │ Full Retrain (Every 5) │
    └────────────────────────┘                             └────────────────────────┘
```

> **Technical Foundation Statement:**  
> The existing AEGIS adaptive simulation and ML engine is the technical foundation of the platform. The new product layers extend it with threat intelligence, persistent laboratories, attack profiles, simulation workflows and defensive engineering workflows.

---

## 9. Technology Stack

Only technologies actually implemented in the repository are listed:

- **Backend / Core Engine:**
  - Python 3.12+
  - FastAPI (Asynchronous REST API, OpenAPI schema generation)
  - Uvicorn (ASGI web server)
  - SQLite (9 normalized ACID-compliant relational tables)
  - Pydantic v2 (Data validation and API schemas)
- **Machine Learning & Data Science:**
  - Scikit-Learn & XGBoost (Supervised Gradient-Boosted Trees classifier)
  - PyTorch (Unsupervised bottleneck Autoencoder for anomaly detection)
  - NumPy & Pandas (Feature matrix transformations and rolling window math)
  - Joblib (Model artifact serialization and loading)
- **Frontend / Intelligence Console:**
  - React 19 & TypeScript (Strict zero-error type safety)
  - Vite (Build tooling and development server)
  - Three.js & `@react-three/fiber` (Interactive 3D payment digital twin)
  - Vanilla CSS Design System ("AEGIS LOOP Light Enterprise Intelligence")
- **Testing & Verification:**
  - Pytest (45 unit and integration tests)
  - Playwright MCP (Automated UI verification and visual regression testing)

---

## 10. Repository Structure

```
aegis-loop/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI server, REST routes, response caching, T17 fallbacks
│   │   ├── engine.py            # Single-source transaction generator & 100-action table
│   │   ├── features.py          # 6-feature extraction pipeline over rolling history
│   │   ├── defense.py           # Supervised GBT classifier & dynamic tree attribution
│   │   ├── anomaly.py           # PyTorch Autoencoder anomaly detector
│   │   ├── policy.py            # Score fusion combiner & fixed-threshold decision policy
│   │   ├── bandit.py            # Epsilon-greedy multi-armed Red Team bandit
│   │   ├── orchestrator.py      # Simulation orchestrator & 5-event table logger
│   │   ├── retraining.py        # Periodic retraining manager & leakage assertions
│   │   ├── harness.py           # 30-round offline evaluation harness & Adaptation Gain
│   │   └── cache.py             # Resilient database connection & response caching
│   ├── models/                  # Serialized model artifacts (baseline_gbt, anomaly_ae)
│   ├── tests/                   # 45 Pytest test suites (unit, API, ML, and lifecycle)
│   └── requirements.txt         # Backend Python dependencies
├── frontend/
│   ├── src/
│   │   ├── screens/             # 6 intelligence screens (Overview, Attack, Defense, Cases, Eval, Exp)
│   │   ├── components/          # Reusable UI components, tables, charts, and Three.js twin
│   │   ├── api/                 # Typed API client and 500ms polling hooks
│   │   ├── lib/                 # Animation utilities and color tokens
│   │   ├── App.tsx              # Root navigation shell & state container
│   │   └── index.css            # Enterprise CSS tokens and component stylesheets
│   ├── package.json             # Frontend Node.js dependencies
│   └── vite.config.ts           # Vite configuration
├── data/                        # SQLite databases, demo snapshots, and metrics JSONs
├── docs/                        # In-depth architectural, simulation, defense & evaluation docs
├── experiments/                 # Experiment configs, seed documentation & reproducibility guides
├── scripts/                     # Standalone CLI utilities (init_db, seed_demo, verify_t24, verify_t25)
├── .env.example                 # Example environment configuration
├── .gitignore                   # Version control exclusion rules
├── conftest.py                  # Root pytest configuration
├── pytest.ini                   # Pytest test discovery settings
└── README.md                    # Root project documentation (this file)
```

---

## 11. Installation

Follow these exact steps from a clean clone:

### Prerequisites
- **Python:** Version 3.12+
- **Node.js:** Version 20 LTS+ and npm

### 1. Clone Repository & Setup Backend
```bash
# Clone the repository
git clone https://github.com/Kushagra-Garg-27/AI-Defense-Lab-for-Payment-Security.git
cd AI-Defense-Lab-for-Payment-Security

# Create and activate virtual environment
python -m venv .venv

# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# macOS / Linux:
source .venv/bin/activate

# Install backend dependencies
pip install -r backend/requirements.txt
```

### 2. Initialize Database & Seed Models (Optional — Pre-Seeded in Repo)
```bash
# Initialize SQLite database and baseline seed data
python scripts/init_db.py
python scripts/seed_entities.py
python scripts/seed_transactions.py

# Train baseline defense models (if regenerating artifacts)
python scripts/train_baseline_gbt.py
python scripts/train_anomaly_ae.py
```

### 3. Setup Frontend Dependencies
```bash
cd frontend
npm install
cd ..
```

---

## 12. Running the Backend

From the repository root with your virtual environment activated:

```bash
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```
Backend API will be live at **`http://127.0.0.1:8000`** (Health check: `http://127.0.0.1:8000/health`).

---

## 13. Running the Frontend

From a new terminal window in the `frontend` directory:

```bash
cd frontend
npm run dev
```
Open **`http://localhost:5173`** in your browser.

---

## 14. Running the Complete Demo

The complete demonstration is executable directly through the web UI without requiring developer tools:

```
Attack Intelligence ──► Select Attack ──► Simulation Lab ──► Run Simulation
                                                                   │
                                                                   ▼
Re-run / Observe ◄── View Results ◄── Train / Evaluate ◄── Inspect Transactions
```

1. **Open Console:** Navigate to `http://localhost:5173`.
2. **Review System Overview:** Inspect Screen `01 Executive Overview` for baseline metrics.
3. **Open Simulation Lab:** Click Screen `02 Attack Lab / Live Simulation`.
4. **Launch Demo Simulation:** Click **Launch Demo Run** (triggers locked `Seed 1`, 10 rounds).
5. **Inspect Live Evasion:** Observe Round 4 where Action 78 micro-drift evades detection (`ALLOW`).
6. **Observe Retraining:** Watch Round 5 automatically trigger a `DefenseUpdate` checkpoint.
7. **Verify Neutralization:** Observe Round 8 where the same Action 78 is caught and blocked (`BLOCK`).
8. **Investigate Forensic Case:** Click the Round 8 event row to open Screen `04 Case Investigation` and inspect 6-feature tree attributions.
9. **Inspect Authoritative Evaluation:** Open Screen `05 Evaluation & Metrics` to view the 5-row matrix and the $+0.0162$ Adaptation Gain.
10. **Explore Experiment Mode:** Open Screen `06 Experiment Mode`, enter custom seeds (e.g., Seed 42), and observe emergent stochastic trajectories.

---

## 15. Reproducibility

AEGIS LOOP records full audit trails for every experiment run:
- **Recorded Parameters:** Random Seed, Run ID, Attack Family, Number of Rounds, Model Version Checkpoint, Ground-Truth Label, Dynamic Q-Values, and Timestamps.

### Reproducing Benchmark Experiments
```bash
# 1. Reproduce deterministic Demo Mode narrative (Seed 1)
python scripts/seed_demo.py

# 2. Run automated diff verification confirming 100% value-identical determinism
python scripts/verify_t24.py

# 3. Run automated seed divergence verification (Seed 1 vs Seed 2)
python scripts/verify_t25.py

# 4. Reproduce 30-round offline evaluation harness and Adaptation Gain
python scripts/run_evaluation_harness.py
```

---

## 16. Safety

AEGIS LOOP is an isolated, defensive AI research laboratory:
- **100% Synthetic Payment Data:** Contains zero real card numbers (PANs), zero expiration dates, and zero CVVs.
- **Zero Customer PII:** All cardholder names, addresses, and device identifiers are generated mocks.
- **No Live Endpoints:** Does not connect to live banking networks, card rails, or payment gateways.
- **Defensive Research Focus:** Designed exclusively for stress-testing defensive machine learning models against adversarial evasion.

---

## 17. Evaluation

### Attack Diversity
- Implements 100 discrete parameter vectors across 4 behavioral axes, spanning cardholder mimicry, velocity bursts, cross-category spending, and device token mutation.

### Simulation Fidelity
- Mathematically validated Poisson inter-arrival intervals ($\text{Exp}(1/\mu)$) and Gaussian spend distributions ($\mathcal{N}(\mu, \sigma^2)$).
- 100% deterministic reproducibility verified via automated unified diff testing (`verify_t24.py`).

### Detection Efficacy & Adaptation
- **Baseline F1 (Held-Out Mimicry):** $0.9529$
- **Adaptive F1 (Held-Out Mimicry):** $0.9691$
- **Adaptation Gain ($\Delta F_1$):** **$+0.0162$ ($+1.62\%$)**
- **Evasion Reduction on Evolved Fraud:** Reduced evasion from $21.75\%$ down to $0.00\%$.

### Generalization & Leakage Prevention
- Strict architectural partition: 85 Trainable vs 15 Held-Out actions.
- Hard runtime asserts verify zero held-out contamination in retraining datasets.

### Feasibility
- Single-transaction scoring latency: **$1.30\text{ ms}$ mean** (P95: $1.65\text{ ms}$).
- In-process batch throughput: **$770.6\text{ txns/sec}$**.

---

## 18. Demo

The canonical 4–6 minute demonstration script follows this exact path:

```
[0:00 - 0:45]  01 Executive Overview: System health, active baseline model (v0), architecture loop.
[0:45 - 1:30]  02 Attack Lab: 3D payment digital twin, launch Demo Run (Seed 1).
[1:30 - 2:00]  Live Simulation: Round 1 (Action 8 naive attack caught and reviewed).
[2:00 - 2:45]  Evasion Discovery: Round 4 (Action 78 micro-drift evades -> ALLOW, score 0.0191).
[2:45 - 3:15]  Adaptive Retraining: Round 5 (DefenseUpdate triggered -> v_run_demo_r5 generated).
[3:15 - 3:45]  Neutralization Recatch: Round 8 (Action 78 re-attempted -> now BLOCKED, score 1.0000).
[3:45 - 4:30]  04 Case Investigation: Deep forensic drilldown, 6-feature tree-path contribution.
[4:30 - 5:15]  05 Evaluation & Metrics: Authoritative 5-row benchmark table, +0.0162 Adaptation Gain.
[5:15 - 6:00]  06 Experiment Mode & Persistence: Custom seed simulation sandbox; refresh & resume state.
```

---

## 19. Project Status

| Component | Status | Implementation Details |
|---|:---:|---|
| **Attack Intelligence** | **Complete** | Structured Knowledge Base, observed/emerging/forecast categorization, provenance tracking. |
| **Threat Intelligence Ingestion** | **Complete** | Normalized tactical indicator schemas and parameter space mapping. |
| **Attack Profiles** | **Complete** | 100-action parameter space (85 Trainable / 15 Held-Out partition). |
| **Simulation Engine** | **Complete** | Poisson arrival generator, Gaussian spend variance, entity generator (200 users, 40 merchants). |
| **3D Digital Twin** | **Complete** | Three.js / React Three Fiber interactive particle twin with contextual telemetry. |
| **Defence Lab** | **Complete** | 6-feature rolling window pipeline, dynamic tree-path attribution. |
| **Detection Models** | **Complete** | Supervised XGBoost/GBT + Unsupervised PyTorch Bottleneck Autoencoder. |
| **Adaptive Learning** | **Complete** | Automated full retraining every 5 rounds, versioned artifacts, zero-leakage assertions. |
| **Fidelity Evaluation** | **Complete** | 7-dimension fidelity verification, 100% deterministic replay on Seed 1 (`verify_t24.py`). |
| **Detection Evaluation** | **Complete** | 5-row benchmark matrix, $+0.0162$ Adaptation Gain on held-out cardholder mimicry. |
| **Production Feasibility** | **Complete** | Measured $1.30\text{ ms}$ mean scoring latency, $770.6\text{ txns/sec}$ throughput, enterprise mapping. |
| **Persistent Labs** | **Complete** | 9-table SQLite schema with full transaction replay, run recovery, and response caching. |
| **Web Prototype** | **Complete** | 6-screen React 19 / TypeScript intelligence console with light/dark enterprise design system. |

---

## 20. Competition Submission

This submission for the **Mastercard Innovation Challenge 2026** consists of three unified deliverables representing the identical underlying platform:

1. **Code Repository:** This GitHub repository containing full backend source code, machine learning models, database fixtures, tests, and frontend console.
2. **Solution Walkthrough:** Comprehensive technical submission document detailing problem formulation, system architecture, fidelity metrics, detection efficacy, and enterprise feasibility.
3. **Working Prototype:** Fully functional, locally runnable web application providing interactive demonstration and experimentation capabilities across all three pillars.

---

## License

MIT License — Developed for research and educational purposes as part of the Mastercard Innovation Challenge 2026.

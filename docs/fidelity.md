# Attack Simulation Fidelity & Environmental Realism

## 1. Simulation Fidelity as a Primary Evaluation Objective

In payment security research, an AI defense laboratory is only as valuable as the **fidelity of its simulation environment**. If synthetic transactions or adversary mutations do not faithfully mirror real payment rails and criminal tactics, defensive models develop artificial biases that fail under live production traffic.

AEGIS LOOP treats **simulation fidelity** as a first-class, quantitatively measured objective across 7 core dimensions.

```
                    ┌────────────────────────────────────────────────────────┐
                    │               SIMULATION FIDELITY MATRIX               │
                    └────────────────────────────────────────────────────────┘

    ┌───────────────────────────┐                     ┌───────────────────────────┐
    │   BEHAVIOURAL COVERAGE    │                     │   DISTRIBUTION SIMILARITY │
    │ 100 Orthogonal Actions    │                     │ Poisson Arrival + Normal  │
    └─────────────┬─────────────┘                     └─────────────┬─────────────┘
                  │                                                 │
                  ▼                                                 ▼
    ┌───────────────────────────┐   ┌────────────────────────┐  ┌───────────────────────────┐
    │   ATTACK-STAGE COVERAGE   │──►│   HIGH-FIDELITY TWIN   │◄─│   EDGE-CASE ROBUSTNESS    │
    │ Full Adversarial Lifecycle│   │   (Safe & Synthetic)   │  │ Micro-Drift, Bursts, MCC  │
    └───────────────────────────┘   └───────────┬────────────┘  └───────────────────────────┘
                  ▲                             │                           ▲
                  │                             ▼                           │
    ┌─────────────┴─────────────┐     ┌──────────────────┐      ┌───────────┴─────────────┐
    │ FEATURE REPRESENTATION    │     │ DETERMINISM (T24)│      │ DATA CONSISTENCY (PII)  │
    │ 6 Non-Leaking Features    │     │ 100% Value Match │      │ Zero PAN / Strict Mock  │
    └───────────────────────────┘     └──────────────────┘      └─────────────────────────┘
```

---

## 2. Quantitatively Measured Fidelity Dimensions

### 1. Behavioural Coverage (Action Space Completeness)
- **Measured Coverage:** 100 discrete parameter combinations spanning 4 independent axes ($5 \times 5 \times 2 \times 2$):
  - Amount Deviation: $[-20\%, -10\%, 0\%, +10\%, +20\%]$
  - Inter-Arrival Cadence: $[1.0\times, 0.5\times, 0.2\times, 0.05\times, 0.01\times]$ ($100\times$ burst velocity)
  - Merchant Strategy: Known cardholder MCCs vs cross-category hopping
  - Device Strategy: Device token reuse vs dynamic new device spoofing
- **Partition Verification:** Strict mathematical separation of 85 Trainable actions and 15 Held-Out actions (`backend/app/engine.py`).

### 2. Attack-Stage Coverage (Lifecycle Completeness)
AEGIS LOOP models the full end-to-end cybercrime lifecycle:
1. **Reconnaissance & Probing:** Low-confidence parameter exploration by the Red Team bandit.
2. **Evasion Discovery:** Exploiting decision boundary blind spots (e.g., Action 78 micro-drift).
3. **Defensive Detection & Triaging:** Supervised scoring, anomaly detection, and score fusion.
4. **Adaptive Remediation:** Automated retraining on hard negative examples.
5. **Neutralization / Recatch:** Verifying previously evading actions are systematically blocked.
6. **Generalization Testing:** Validating held-out out-of-distribution resilience.

### 3. Feature-Level Representation (Temporal Integrity)
- Evaluates exactly 6 engineered features derived from real-time rolling cardholder transaction histories:
  `amount_vs_median_ratio`, `time_delta_vs_median_cadence`, `mcc_match_top5`, `device_seen_before`, `rolling_24h_count`, `rolling_24h_amount`.
- Zero lookahead bias: all features compute strictly on timestamps $t_{\text{prev}} < t_{\text{curr}}$.

### 4. Distribution Similarity & Mathematical Realism
- **Poisson Arrival Modeling:** Cardholder transaction intervals follow an Exponential distribution with archetype-calibrated parameters ($24\text{h}$, $240\text{h}$, $432\text{h}$ mean gaps).
- **Gaussian Spend Modeling:** Transactions incorporate calibrated Gaussian variance ($\mathcal{N}(\mu, \sigma^2)$) ensuring synthetic transactions exhibit realistic spending noise rather than artificial constants.

### 5. Edge-Case Coverage
- **Micro-Amount Drift:** Adversaries attempting small fraction variations ($+10\%$) that slip beneath static standard-deviation thresholds.
- **Rapid Velocity Bursts:** Sub-minute bursts ($0.01\times$ inter-arrival multipliers) simulating botnet automated credential stuffing.
- **Cross-Category Rotation:** Rotating across non-standard merchant categories (e.g., electronic gift cards vs grocery).
- **Device Fingerprint Spoofing:** Simulating cookie clearing and emulator fingerprint mutations.

### 6. Determinism & Repeatability (T24 & T25 Verification)
- **Canonical Demo Determinism (T24):** Verified via `scripts/verify_t24.py` — executing `seed_demo.py` in isolated sub-processes produces **100% value-identical stdout logs and database records** (diff verification passes with 0 line differences).
- **Seed Divergence (T25):** Verified via `scripts/verify_t25.py` — running distinct seeds (Seed 1 vs Seed 2) produces genuine structural divergence across $10/10$ simulation rounds, proving the simulation is dynamic rather than hardcoded.

### 7. Synthetic Data Consistency & Zero-PII Safety
- Contains zero real cardholder Primary Account Numbers (PANs), zero CVVs, zero live cardholder names, and zero connections to production payment rails.
- All entities ($N=200$ cardholders, $N=40$ merchants) are generated through deterministic pseudo-random generators (`scripts/seed_entities.py`).

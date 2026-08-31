# Pillar 1: ATTACK — Threat Intelligence & Knowledge Base

## 1. Overview & Threat Intelligence Pipeline

The **Attack Intelligence** pillar of AEGIS LOOP transforms raw threat intelligence and observed payment cybercrime tactics into structured, executable simulation scenarios. 

Rather than treating low-level behavioural mutations as ad-hoc parameter combinations, AEGIS LOOP structures attacks into formal **Attack Profiles** tied to real-world threat actors, cybercrime patterns, and empirical fraud campaigns.

```
┌───────────────────────────────┐
│     THREAT INTELLIGENCE       │  Ingested threat feeds, dark web intelligence,
│    Observed • Emerging •      │  fraud incident reports, and tactical payment
│          Forecast             │  telemetry indicators.
└───────────────┬───────────────┘
                ▼
┌───────────────────────────────┐
│    ATTACK KNOWLEDGE BASE      │  Structured catalog of normalized attack families,
│    Classification & Schema    │  MITRE ATT&CK / CAPEC mappings, and provenance.
└───────────────┬───────────────┘
                ▼
┌───────────────────────────────┐
│        ATTACK PROFILES        │  Cardholder Mimicry, Micro-Amount Velocity,
│     Tactics, Techniques, &    │  Merchant Category Hopping, Device Spoofing,
│     Behavioral Parameters     │  and Account Takeover (ATO) scenarios.
└───────────────┬───────────────┘
                ▼
┌───────────────────────────────┐
│    ACTION SPACE MAPPING       │  100 discrete parameter vectors partitioned into
│   85 Trainable / 15 Held-Out  │  85 Trainable (live exploration) and 15 Held-Out
│         (Engine.py)           │  (cardholder mimicry reserved for evaluation).
└───────────────────────────────┘
```

---

## 2. Attack Categorization & Provenance

Attacks within the AEGIS Knowledge Base are categorized across three strategic horizons:

1. **Observed Attacks (Established Baseline):**
   - Historically documented fraud patterns (e.g., high-velocity bursts, large amount spikes, foreign merchant categories, new device fingerprints).
   - Used to train the initial frozen Baseline GBT model.
2. **Emerging Attacks (Adaptive Adversary Exploration):**
   - Novel attack variants discovered through continuous probing (e.g., micro-amount drift under merchant velocity limits, staggered inter-arrival cadences, subtle merchant category rotation).
   - Explored dynamically by the Red Team bandit during live simulation.
3. **Forecasted Attacks (Held-Out Evaluation Family):**
   - Sophisticated future threat vectors designed to evade both supervised and anomaly detectors (specifically: high-fidelity **Cardholder Mimicry**).
   - Strictly reserved for the offline evaluation harness to measure genuine generalization.

### Provenance Tracking
Each attack profile in the Knowledge Base tracks comprehensive provenance metadata:
- **Origin Source:** Threat intelligence feed, synthetic red-teaming exploration, or historical payment incident.
- **Threat Actor Category:** Automated botnet, sophisticated fraud ring, opportunistic credential stuffer, or synthetic identity syndicate.
- **Target Channel:** Card-Not-Present (CNP) e-commerce, mobile wallet tokenization, point-of-sale terminal, or recurring subscription billing.
- **Associated Indicators:** Parameter deviation thresholds, device fingerprint churn rate, and merchant category rotation index.

---

## 3. 100-Action Parameter Space Specification

The core transaction mutation engine (`backend/app/engine.py`) defines a complete 100-action parameter space across 4 orthogonal behavioral dimensions ($5 \times 5 \times 2 \times 2 = 100$ combinations):

$$\text{Action ID} = (\text{amt\_idx} \times 20) + (\text{ivl\_idx} \times 4) + (\text{mcc\_idx} \times 2) + \text{dev\_idx}$$

| Dimension | Parameter | Values / Levels | Description |
|---|---|---|---|
| **Dim 0** | `amount_deviation` | $[-0.20, -0.10, 0.00, +0.10, +0.20]$ | Percentage deviation relative to the target cardholder's historical median transaction spend. |
| **Dim 1** | `interval_multiplier` | $[1.0, 0.50, 0.20, 0.05, 0.01]$ | Multiplier applied to cardholder's mean inter-arrival gap ($1.0 = \text{normal cadence}$, $0.01 = 100\times \text{faster burst}$). |
| **Dim 2** | `merchant_strategy` | `["stay_in_usual", "rotate_across"]` | `stay_in_usual`: restricts purchases to cardholder's top 5 MCCs; `rotate_across`: selects unfamiliar merchant categories. |
| **Dim 3** | `device_strategy` | `["reuse_known", "new_device"]` | `reuse_known`: reuses cardholder's primary device token; `new_device`: introduces an unrecognized device fingerprint. |

---

## 4. Trainable vs. Held-Out Partition Invariant

To guarantee scientific evaluation integrity and prevent data leakage:

- **Trainable Action Space ($N=85$):**
  Indices available to the live simulation orchestrator and Red Team bandit. Spans high-variance amounts, rapid intervals, unfamiliar MCCs, and new devices.
- **Held-Out Action Space ($N=15$):**
  Reserved exclusively for the offline Evaluation Harness (`backend/app/harness.py`). Represents the pure **Cardholder Mimicry** profile:
  - $\text{amount\_deviation} \in \{-0.10, 0.00, +0.10\}$ (indices 1, 2, 3)
  - $\text{merchant\_strategy} = \text{stay\_in\_usual}$ (index 0)
  - $\text{device\_strategy} = \text{reuse\_known}$ (index 0)
  - $\text{interval\_multiplier} \in \text{All 5 levels}$ (indices 0..4)
  - Calculation: $3 \times 5 \times 1 \times 1 = 15 \text{ actions}$.

```python
# Verified invariant in backend/app/engine.py
assert len(HELD_OUT_ACTIONS) == 15
assert len(TRAINABLE_ACTIONS) == 85
assert HELD_OUT_ACTIONS.isdisjoint(TRAINABLE_ACTIONS)
```

The system asserts at runtime that **zero held-out actions ever enter the training set of any retrained model version**, guaranteeing that adaptation gains reflect true out-of-distribution generalization.

# Pillar 2: SIMULATION — Synthetic Payment Generation & Digital Twin

## 1. Overview & Simulation Architecture

The **Simulation Lab** provides a high-fidelity, safe, and fully synthetic payment laboratory. It simulates realistic transaction flows, cardholder spending dynamics, merchant ecosystems, and adversarial attacks without interacting with live banking rails or exposing real cardholder data.

```
┌────────────────────────────────────────────────────────┐
│             REAL-WORLD / THREAT INTELLIGENCE           │
└───────────────────────────┬────────────────────────────┘
                            ▼
┌────────────────────────────────────────────────────────┐
│                     ATTACK PROFILE                     │
└───────────────────────────┬────────────────────────────┘
                            ▼
┌────────────────────────────────────────────────────────┐
│                  SIMULATION SCENARIO                   │
└───────────────────────────┬────────────────────────────┘
                            ▼
┌────────────────────────────────────────────────────────┐
│                 BEHAVIOURAL PARAMETERS                 │
│        Amount Deviation • Cadence Multiplier •         │
│          Merchant Strategy • Device Strategy           │
└───────────────────────────┬────────────────────────────┘
                            ▼
┌────────────────────────────────────────────────────────┐
│                      AEGIS ACTION                      │
│            Discrete Action Vector (0..99)              │
└───────────────────────────┬────────────────────────────┘
                            ▼
┌────────────────────────────────────────────────────────┐
│                 SYNTHETIC TRANSACTION                  │
│       ID, User, Merchant, Device, Amount, Time         │
└────────────────────────────────────────────────────────┘
```

> [!IMPORTANT]
> **Safety Guarantee:** The AEGIS LOOP prototype operates entirely on synthetic data. It contains **no real card numbers (PANs), no real customer PII, no real credentials, and no connections to live payment endpoints**.

---

## 2. Statistical Generation Models

All transactions are generated through the centralized engine in `backend/app/engine.py`:

### 1. Cardholder Archetypes & Timing Model (Poisson Arrival)
Cardholder inter-arrival times are generated via a **Poisson point process** where inter-transaction gaps $\Delta t$ follow an Exponential distribution:
$$\Delta t \sim \text{Exponential}\left(\frac{1}{\mu_{\text{gap}}}\right)$$
where $\mu_{\text{gap}}$ is parameterized by cardholder spending archetype:
- **Frequent Small Spender (Transit / Coffee / Groceries):** $\mu_{\text{gap}} \approx 24\text{ hours}$ (~1 txn/day).
- **Monthly Bill Payer:** $\mu_{\text{gap}} \approx 240\text{ hours}$ (~1 txn/10 days).
- **Occasional Big-Ticket Shopper:** $\mu_{\text{gap}} \approx 432\text{ hours}$ (~1 txn/18 days).

When an attack occurs, the mean gap is scaled by the selected `interval_multiplier` (e.g., $0.01$ creates an aggressive burst $100\times$ faster than normal).

### 2. Spend Amount Model (Gaussian Noise)
- **Legitimate Transactions:**
  $$\text{Amount} \sim \max\left(0.01, \mathcal{N}\left(\mu_{\text{spend}}, \sigma_{\text{spend}}^2\right)\right)$$
- **Attack Transactions:**
  $$\text{Amount} = \max\left(0.01, \mu_{\text{spend}} \cdot (1 + \text{amount\_deviation}) + \mathcal{N}\left(0, \sigma_{\text{spend}}^2\right)\right)$$
  Adding calibrated Gaussian noise ensures attacks do not produce static, artificial price spikes.

### 3. Merchant & MCC Categorization
The ecosystem models 40 synthetic merchants across retail, dining, travel, digital goods, and luxury sectors with assigned risk weights and historical cardholder affinity sets.

---

## 3. Red Team Adversary: Reinforcement Learning Bandit

The adversary agent (`backend/app/bandit.py`) is formulated as an **$\epsilon$-greedy contextual multi-armed bandit** exploring the 85 trainable actions:

- **State / Action Space:** Exactly 85 trainable action vectors (held-out actions structurally excluded).
- **Action Selection Policy:**
  $$\text{Action } a_t = \begin{cases} \text{UniformRandom}(\mathcal{A}_{\text{train}}), & \text{with probability } \epsilon_t \\ \arg\max_{a \in \mathcal{A}_{\text{train}}} Q(a), & \text{with probability } 1 - \epsilon_t \end{cases}$$
- **Epsilon Schedule:** Starts at $\epsilon_1 = 0.30$, decays by $0.02$ per round down to a minimum floor of $0.05$:
  $$\epsilon_t = \max(0.05, 0.30 - 0.02 \cdot (t - 1))$$
- **Reward Function:** The adversary receives positive reinforcement for successfully evading a block:
  $$\text{Reward } R = \begin{cases} 1.0, & \text{if decision} \in \{\text{"allow"}, \text{"review"}\} \\ 0.0, & \text{if decision} = \text{"block"} \end{cases}$$
- **Value Update Rule (Q-Learning with $\alpha = 0.10$):**
  $$Q(a) \leftarrow Q(a) + 0.10 \cdot (R - Q(a))$$

---

## 4. 3D Payment Digital Twin & Environmental Telemetry

The frontend features an interactive, high-performance **Three.js 3D Digital Twin** (`frontend/src/components/three/ThreeBackground.tsx`):
- Renders transaction volume streams and adversarial network nodes in 3D space.
- Contextual color shifts dynamically between defensive screens (indigo/cyan) and adversarial attack execution (crimson/amber).
- Integrates with the Page Visibility API to pause rendering when backgrounded and respects `prefers-reduced-motion`.

---

## 5. Demo Mode vs. Experiment Mode

| Feature | Demo Mode (Canonical Walkthrough) | Experiment Mode (Parameter Sandbox) |
|---|---|---|
| **Entry Point** | `scripts/seed_demo.py` / UI Demo Action | `POST /api/runs` (`mode: "experiment"`) |
| **Random Seed** | Locked `Seed 1` | User-selected (1 to 999,999) |
| **Rounds** | 10 Rounds (8-Scene Narrative) | 10 to 50 Rounds |
| **Adversarial Trajectory** | Deterministic: R4 A78 Allow $\rightarrow$ R5 Retrain $\rightarrow$ R8 A78 Block | Fully emergent stochastic trajectory |
| **Labeling** | Official Judged Walkthrough | Prominently marked `NOT THE JUDGED WALKTHROUGH` |
| **Execution Time** | $\approx 3\text{--}5$ seconds | $\approx 2\text{--}15$ seconds |

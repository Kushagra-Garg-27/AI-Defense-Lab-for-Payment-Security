# Official Walkthrough & Demonstration Guide (4–6 Minutes)

## 1. Demonstration Overview

This guide provides the exact step-by-step walkthrough for evaluating **AEGIS LOOP** during competition judging. The demo is completely self-contained, requires **zero developer tools or terminal commands during execution**, and showcases the full closed-loop adaptive dynamic in **4 to 6 minutes**.

```
    ┌────────────────────────┐
    │ 01 EXECUTIVE OVERVIEW  │  System health, lifecycle workflow, Adaptation Gain metric
    └───────────┬────────────┘
                ▼
    ┌────────────────────────┐
    │    02 ATTACK LAB       │  Live event streaming, 3D digital twin, evasion & recatch narrative
    └───────────┬────────────┘
                ▼
    ┌────────────────────────┐
    │   03 DEFENSE CENTER    │  Model checkpoints, retraining trigger events, drift telemetry
    └───────────┬────────────┘
                ▼
    ┌────────────────────────┐
    │ 04 CASE INVESTIGATION  │  Deep forensic drilldown, 6-feature tree attribution
    └───────────┬────────────┘
                ▼
    ┌────────────────────────┐
    │ 05 EVALUATION & METRICS│  5-row benchmark comparison matrix, Adaptation Gain formula
    └───────────┬────────────┘
                ▼
    ┌────────────────────────┐
    │   06 EXPERIMENT MODE   │  Interactive parameter sandbox, seed divergence verification
    └────────────────────────┘
```

---

## 2. Step-by-Step 8-Scene Demonstration Script

### Scene 1: Executive Overview & Baseline State (0:00 – 0:45)
1. Open the application at **`http://localhost:5173`**.
2. Point out the **Closed-Loop Lifecycle Pipeline** (`Identify -> Simulate -> Detect -> Adapt -> Evaluate`).
3. Highlight the headline metrics: Active Model Version (`v0_baseline`), Total Protected Transactions, and the live adaptation status.

### Scene 2: Attack Lab & Red Team Activation (0:45 – 1:30)
1. Navigate to **`02 Attack Lab / Live Simulation`**.
2. Observe the interactive **Three.js 3D Digital Twin** rendering transaction flows.
3. Click **Launch Demo Run** (triggers locked `Seed 1`, 10 simulation rounds).
4. Watch the real-time event streaming table populate with composite risk scores ($0.6\cdot\text{GBT} + 0.4\cdot\text{AE}$).

### Scene 3: Naive Attack Caught (1:30 – 2:00)
1. Observe **Round 1 (Action 8)**: Naive parameter perturbation flagged as `REVIEW` ($\text{Final Score} = 0.4000$).
2. The Red Team bandit receives a neutral reward ($1.0$) and updates $Q(s, a)$ values to explore more subtle parameter mutations.

### Scene 4: Adversary Probing & Evasion Discovery (2:00 – 2:45)
1. Observe **Round 4 (Action 78 - Micro-Drift Evasion)**:
   - Action 78 parameters: `amount_deviation: +0.10`, `interval_multiplier: 0.01` ($100\times$ burst), `merchant_strategy: rotate_across`, `device_strategy: reuse_known`.
   - **Result: `ALLOW` ($\text{Final Score} = 0.0191$)** — The adversary successfully finds a blind spot in the static baseline model and evades detection!
   - Adversary Q-value for Action 78 surges from $0.1000 \rightarrow 0.2710$.

### Scene 5: Automated Retraining Trigger (2:45 – 3:15)
1. Observe **Round 5 (Retraining Checkpoint)**:
   - The orchestrator logs a `DefenseUpdateTrigger` event.
   - The backend retraining job aggregates base transactions with the newly discovered adversarial examples.
   - A new model checkpoint (`v_run_demo_r5`) is generated and hot-swapped live without stopping the simulation loop.

### Scene 6: Remediated Recatch Verification (3:15 – 3:45)
1. Observe **Round 8 (Action 78 Re-Attempt)**:
   - The adversary attempts the exact same Action 78 vector that previously evaded at Round 4.
   - **Result: `BLOCK` ($\text{Final Score} = 1.0000$)** — The retrained adaptive defense now catches the evasion pattern!
   - Proves the closed-loop adaptation successfully closed the vulnerability.

### Scene 7: Forensic Case Investigation (3:45 – 4:30)
1. Click on the Round 8 transaction row to open **`04 Case Investigation`**.
2. Inspect the **6-Feature Attribution Breakdown**:
   - Cardholder spending baseline vs current transaction amount ($+10\%$).
   - Inter-arrival cadence ($100\times$ acceleration vs median interval).
   - Dynamic tree-path contribution chart showing relative feature importance.
3. Demonstrate the human-in-the-loop analyst review controls.

### Scene 8: Evaluation of Record & Experiment Mode (4:30 – 5:30)
1. Navigate to **`05 Evaluation & Metrics`**:
   - Review the authoritative **5-Row Benchmark Evaluation Matrix**.
   - Review the mathematical formula: $\Delta F_1 = F_1(\text{Adaptive, Held-Out}) - F_1(\text{Baseline, Held-Out})$.
   - Confirm the verified **$+0.0108 \text{ to } +0.0162$ ($+1.62\%$) Adaptation Gain** on held-out cardholder mimicry with $0.0\%$ false positive degradation.
2. Navigate to **`06 Experiment Mode`**:
   - Input custom parameters (e.g., Seed 42, 20 Rounds) to demonstrate that the simulation is dynamic and non-hardcoded.
   - Observe the distinct emergent trajectory with the persistent `NOT THE JUDGED WALKTHROUGH` safety banner.
3. Refresh the browser to demonstrate persistent session recovery from SQLite.

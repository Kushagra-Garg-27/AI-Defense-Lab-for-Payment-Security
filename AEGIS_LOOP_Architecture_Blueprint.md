# AEGIS LOOP — High-Level Development Architecture

Companion blueprint to the finalized T1–T27 backlog. This does not change any task, formula, schema field, or acceptance criterion — it shows how the pieces already specified connect, so the team has one shared mental model while running parallel Antigravity sessions. Every component below maps to a specific task ID; nothing here introduces a technology beyond what T1 already names (FastAPI, SQLite, React + TypeScript + Vite, scikit-learn/xgboost, PyTorch or `MLPRegressor`).

---

## 1. Architecture Diagram

```mermaid
flowchart TD
    subgraph FE["FRONTEND — React + TS + Vite (T18-T23)"]
        SCREENS["5 screens: Executive Overview, Attack Lab,\nDefense Center, Case Investigation, Evaluation & Metrics"]
        CLIENT["Typed API client + 500ms polling hook (T18)"]
        SCREENS --> CLIENT
    end

    subgraph API["BACKEND / API layer — FastAPI, in-process (T13-T17)"]
        EP_RUNS["POST/GET /api/runs (T13)"]
        EP_EVENTS["GET /api/runs/id/events (T14)"]
        EP_METRICS["GET /api/runs/id/metrics (T15)"]
        EP_CASES["GET /api/cases/txn_id (T16)"]
        FALLBACK["Failure fallbacks (T17)"]
    end

    subgraph ENTRY["RUN ENTRY POINTS"]
        DEMO["seed_demo.py - Demo Mode (T24)"]
        EXP["Experiment Mode form (T25)"]
    end

    subgraph ORCH["SIMULATION ORCHESTRATOR (T10)"]
        LOOP["Round loop:\nATTACK -> SIMULATE -> DEFENSE -> RESULTS ->\nATTACKER-LEARNS -> DEFENSE-ADAPTS"]
    end

    subgraph ENV["SYNTHETIC DATA / ENVIRONMENT (T3, T4)"]
        GEN["Cardholder + merchant generator (T3)"]
        MUT["generate_transaction (T4)\n100 actions -> 85 TRAINABLE / 15 HELD-OUT"]
        GEN --> MUT
    end

    subgraph FEAT["FEATURE PIPELINE (T5)"]
        F6["6 features, computed from transactions table"]
    end

    subgraph DEF["DEFENSE STACK"]
        GBT["Baseline GBT (T6) - frozen"]
        AE["Autoencoder (T7) - legit-only"]
        POLICY["Decision policy (T8)\n0.6 x gbt + 0.4 x anomaly, fixed thresholds"]
        GBT --> POLICY
        AE --> POLICY
    end

    subgraph ATTACKER["RED TEAM BANDIT (T9)"]
        BANDIT["Epsilon-greedy bandit\nTRAINABLE_ACTIONS only"]
    end

    subgraph RETRAINSG["RETRAINING JOB (T11)"]
        RETRAIN["Full retrain every 5 rounds\nGBT + Autoencoder"]
    end

    subgraph EVALSG["EVALUATION HARNESS (T12)"]
        HARNESS["30-round offline run\n3 conditions -> Adaptation Gain"]
    end

    subgraph DB["SQLITE - 9 TABLES (T2)"]
        DBCORE[("users, merchants,\ntransactions, runs")]
        DBEVENTS[("attack_attempts, detection_results,\nattacker_updates, defense_update_triggers,\ndefense_updates")]
    end

    DEMO --> EP_RUNS
    EXP --> EP_RUNS
    EP_RUNS --> LOOP
    LOOP -->|ATTACK| BANDIT
    BANDIT -->|action_params| MUT
    MUT -->|attack transaction| DBCORE
    MUT -.->|bulk legit + baseline seed data| DBCORE
    DBCORE -->|SIMULATE| F6
    F6 -->|6 features| GBT
    F6 -->|6 features| AE
    POLICY -->|DEFENSE + RESULTS| DBEVENTS
    DBEVENTS -->|reward signal| BANDIT
    BANDIT -->|ATTACKER-LEARNS| DBEVENTS
    LOOP -->|every 5 rounds - DEFENSE-ADAPTS| RETRAIN
    DBEVENTS -->|cumulative attack log| RETRAIN
    RETRAIN -->|new model_version| DBEVENTS
    RETRAIN -.->|replaces frozen copy| GBT
    RETRAIN -.->|replaces frozen copy| AE
    MUT -->|fresh HELD_OUT txns, eval-only| HARNESS
    DBEVENTS -->|labels + scores + Q-values| HARNESS
    HARNESS -->|5-row table + Adaptation Gain| EP_METRICS
    DBCORE --> EP_RUNS
    DBEVENTS --> EP_EVENTS
    DBCORE --> EP_CASES
    F6 --> EP_CASES
    POLICY --> EP_CASES
    EP_RUNS & EP_EVENTS & EP_METRICS & EP_CASES -.-> FALLBACK
    EP_RUNS --> CLIENT
    EP_EVENTS --> CLIENT
    EP_METRICS --> CLIENT
    EP_CASES --> CLIENT
```

### The four questions, answered directly

| Layer | Contains | Task IDs |
|---|---|---|
| **Runs in the backend** (API/orchestration shell) | FastAPI routes, request validation, run lifecycle, cursor pagination, failure fallbacks | T13, T14, T15, T16, T17 |
| **Runs as ML / simulation modules** (pure Python, called in-process by the backend) | Entity generator, mutation engine + action partition, feature pipeline, GBT, autoencoder, decision policy, bandit, orchestrator loop, retraining job, evaluation harness | T3, T4, T5, T6, T7, T8, T9, T10, T11, T12 |
| **Persisted in the database** | The 9 SQLite tables: `users`, `merchants`, `transactions`, `runs`, `attack_attempts`, `detection_results`, `attacker_updates`, `defense_update_triggers`, `defense_updates` | T2 |
| **Consumed by the frontend, through APIs only** | `POST/GET /api/runs`, `GET /api/runs/{id}/events`, `GET /api/runs/{id}/metrics`, `GET /api/cases/{transaction_id}` — nothing else. No direct DB access, no direct model access from the browser. | T13–T16, via the T18 typed client |

**Important:** "backend" and "ML/simulation modules" are a *folder-level* separation of concerns, not a network boundary. T13 is explicit — everything runs **in-process, no microservices**. The distinction above is about how you organize the codebase, not how you deploy it.

---

## 2. Component Breakdown

| # | Component | Task(s) | Inputs | Outputs | Key interface |
|---|---|---|---|---|---|
| 1 | **Frontend** | T18–T23 | API responses only | Rendered UI; user actions (launch run, click a case) | One typed API client wrapping all 4 endpoints + a 500ms polling hook used only by live screens |
| 2 | **Backend / API** | T13–T17 | HTTP requests | JSON responses | `POST/GET /api/runs`, `GET /events`, `GET /metrics`, `GET /cases/{id}` |
| 3 | **Simulation orchestrator** | T10 | Run config (mode, seed, rounds, attack_family) | 5 event-table rows per round | Round loop: ATTACK → SIMULATE → DEFENSE → RESULTS → ATTACKER-LEARNS → DEFENSE-ADAPTS |
| 4 | **Synthetic data / environment** | T3, T4 | None (T3) / `(user, action_params)` (T4) | `users`/`merchants` rows (T3); one `transactions` row (T4) | `generate_transaction(user, action_params=None)` — the *only* transaction-generation path in the codebase; called by the seed script, the bandit, and the evaluation harness alike |
| 5 | **Feature pipeline** | T5 | A transaction + the `transactions` table (rolling window) | 6 named features | Pure function, no side effects, reads only `transactions` |
| 6 | **Baseline GBT defense** | T6 | 6 features | `gbt_score` | `predict_proba`; trained once on legit vs. baseline-attack only; frozen — never retrained outside its own script |
| 7 | **Autoencoder anomaly defense** | T7 | 6 features (legitimate-only training) | `anomaly_score`, normalized to ~[0,1] | Reconstruction error; only ever updated via T11 |
| 8 | **Decision policy** | T8 | `gbt_score`, `anomaly_score` | `final_score`, `decision` | `final_score = 0.6·gbt + 0.4·anomaly`; thresholds 0.4/0.75 as named constants in one place |
| 9 | **Red Team bandit** | T9 | This run's own (action, detected) history | Next `action_params`, drawn only from `TRAINABLE_ACTIONS` | ε-greedy; `Q(a) ← Q(a) + α(reward − Q(a))`, α=0.1; ε: 0.3 → 0.05 floor, −0.02/round |
| 10 | **Retraining job** | T11 | Cumulative run log + original legit/baseline set | New `model_version`; refreshed GBT + autoencoder artifacts | Full retrain (not incremental), every 5 rounds; asserts zero `HELD_OUT_ACTIONS` rows in its training data |
| 11 | **Evaluation harness** | T12 | Frozen Baseline (T6/T7) + current Adaptive (T11) + fresh `HELD_OUT_ACTIONS` transactions | 5-row Precision/Recall/F1/FPR table + Adaptation Gain | Standalone 30-round batch job — **not** part of the live per-round loop |
| 12 | **SQLite database** | T2 | Writes from orchestrator, retraining job, harness | Reads from the API layer | 9 tables, single file, in-process access only (no DB service) |
| 13 | **Demo Mode / Experiment Mode** | T24, T25 | Locked seed from offline seed-search (Demo) or user form input (Experiment) | Identical `POST /api/runs` call | Same code path both ways — `mode` is a label on the `runs` row, never a behavior branch |

### Logging / event flow (cross-cutting, not a separate module)

Everything the orchestrator does is expressed as a row in one of 5 event tables — **if it isn't a row, it didn't happen**:

`AttackAttempt → attack_attempts` · `DetectionResult → detection_results` · `AttackerUpdate → attacker_updates` · `DefenseUpdateTrigger → defense_update_triggers` · `DefenseUpdate → defense_updates`

These are the single substrate every downstream consumer reads — the live event feed (T14), the retraining job (T11), and the evaluation harness (T12) all read the *same* rows the orchestrator wrote. No component keeps parallel in-memory state that isn't also logged.

### Implementation notes flagged, not decided, by this blueprint

- **Model artifact versioning (T11/T17):** "previous model version stays live on failure" only works if artifacts are stored per-version on disk (e.g. `backend/models/{version}/`) rather than overwritten in place. This is a direct consequence of T11/T17's own acceptance criteria, not a new requirement.
- **Evaluation harness output storage (T12 → T15):** the schema is deliberately capped at exactly 9 tables, and none of them is a metrics table. So T15 either (a) re-invokes the harness's own computation as the one source of truth and caches the result per `run_id`, or (b) reads a run-scoped artifact (e.g. JSON) the harness writes after it runs. Either satisfies "do not recompute independently" — pick one at T15 build time; this blueprint intentionally doesn't choose for you.

---

## 3. End-to-End Data Flow

**Before round 1 of any run (one-time seed phase, not part of the live loop):** T3 generates the 200 cardholders and 40 merchants → T4's `generate_transaction` is called in bulk (no `action_params`) to produce legitimate history, and with a fixed baseline tuple to produce baseline-attack history → T6 and T7 train once on that historical set, producing the initial frozen Baseline Defense artifacts. Only after this exists can any run (Demo or Experiment) begin.

**Per-round loop**, once a run starts:

```mermaid
sequenceDiagram
    autonumber
    participant FE as Frontend
    participant API as Backend API
    participant ORCH as Orchestrator
    participant BANDIT as Red Team Bandit
    participant ENV as Mutation Engine
    participant FEAT as Feature Pipeline
    participant GBT as Baseline GBT
    participant AE as Autoencoder
    participant POL as Decision Policy
    participant DB as SQLite
    participant RETRAIN as Retraining Job

    FE->>API: POST /api/runs (mode, seed, num_rounds, attack_family)
    API->>ORCH: start run
    ORCH->>DB: insert runs row, status=running

    loop each round
        ORCH->>BANDIT: ATTACK - request next action
        BANDIT->>BANDIT: choose action - argmax Q or random, TRAINABLE_ACTIONS only
        BANDIT->>ENV: generate_transaction(user, action_params)
        ENV->>DB: SIMULATE - insert transactions row
        ORCH->>DB: insert attack_attempts row
        ORCH->>FEAT: compute 6 features for this transaction
        FEAT->>GBT: 6 features
        FEAT->>AE: 6 features
        GBT-->>POL: gbt_score
        AE-->>POL: anomaly_score
        POL->>POL: DEFENSE - compute final_score, decision
        POL->>DB: RESULTS - insert detection_results row
        DB-->>BANDIT: decision (reward = 1 if not blocked, else 0)
        BANDIT->>BANDIT: ATTACKER-LEARNS - Q-update, epsilon decay
        BANDIT->>DB: insert attacker_updates row
        opt round is a multiple of 5
            ORCH->>DB: insert defense_update_triggers row
            ORCH->>RETRAIN: DEFENSE-ADAPTS - retrain from cumulative log
            RETRAIN->>DB: read labeled attack_attempts + detection_results
            RETRAIN->>DB: insert defense_updates row (new model_version)
            RETRAIN--)GBT: replace frozen copy with new version
            RETRAIN--)AE: replace frozen copy with new version
        end
    end

    FE->>API: GET /api/runs/id/events since=cursor (poll every 500ms)
    API->>DB: read event tables after cursor
    API-->>FE: events, next_cursor
```

**Evaluation (T12), separately, on demand:** not a per-round step. It runs its own full 30-round experiment-mode simulation for conditions (a) known/baseline attacks and (b) the bandit's own evolved strategies, *plus* a direct call to `generate_transaction` using `HELD_OUT_ACTIONS` for condition (c) — transactions neither model has ever seen. It compares the frozen Baseline (T6/T7) against the current post-retrain Adaptive state (T11) across all three, producing the 5-row table and the Adaptation Gain. This is the job that gets hand-verified before it goes near a deck.

**Demo Mode vs. Experiment Mode:** identical downstream path. `seed_demo.py`'s entire job happens *before* the `POST /api/runs` call — an offline search across candidate seeds against the unmodified production algorithm, locking in the one whose real emergent behavior produces the evade → retrain → catch story, then launching with `mode="demo"` and `attack_family` switching to `held_out` for the back half. Experiment Mode calls the same endpoint with user-chosen values and `mode="experiment"`. `mode` is stored purely for UI labeling ("not the judged walkthrough") — it never changes orchestrator, bandit, or policy behavior.

---

## 4. Development Dependency Map

This visualizes the "Depends on" column already in the backlog's task table — nothing reordered, nothing added.

```mermaid
flowchart LR
    subgraph FOUND["FOUNDATION"]
        T1["T1 Repo scaffold"] --> T2["T2 SQLite schema"] --> T3["T3 Cardholder/merchant gen"] --> T4["T4 Mutation engine +\nheld-out partition"] --> T5["T5 Feature pipeline"]
    end
    subgraph MLCORE["ML CORE"]
        T6["T6 Baseline GBT"]
        T7["T7 Autoencoder"]
        T8["T8 Decision policy"]
        T9["T9 Red Team bandit (VERIFY)"]
        T10["T10 Orchestrator + logging"]
        T11["T11 Retraining (VERIFY)"]
        T12["T12 Evaluation harness (VERIFY)"]
    end
    subgraph BACK["BACKEND"]
        T13["T13 POST/GET /api/runs"]
        T14["T14 GET /events"]
        T15["T15 GET /metrics"]
        T16["T16 GET /cases"]
        T17["T17 Fallbacks"]
    end
    subgraph FRONT["FRONTEND"]
        T18["T18 Scaffolding"]
        T19["T19 Executive Overview"]
        T20["T20 Attack Lab"]
        T21["T21 Defense Center"]
        T22["T22 Case Investigation"]
        T23["T23 Evaluation & Metrics"]
    end
    subgraph SHIP["SHIP"]
        T24["T24 Demo Mode (VERIFY)"]
        T25["T25 Experiment Mode"]
        T26["T26 Deployment"]
        T27["T27 Acceptance run"]
    end

    T5 --> T6 & T7
    T6 & T7 --> T8
    T4 & T8 --> T9
    T9 --> T10
    T10 --> T11 --> T12
    T10 --> T13
    T13 --> T14
    T12 & T13 --> T15
    T8 & T13 --> T16
    T13 & T14 & T15 & T16 --> T17
    T13 -. OpenAPI contract .-> T18
    T15 & T18 --> T19
    T14 & T18 --> T20
    T15 & T16 & T18 --> T21
    T16 & T20 --> T22
    T15 & T18 --> T23
    T10 & T19 & T20 & T21 & T22 & T23 --> T24
    T13 & T18 --> T25
    T24 --> T26
    T24 & T25 & T26 --> T27
```

**Critical path:** T1→T2→T3→T4→T5→T6/T7→T8→T9→T10→T11→T12 is a strict chain — this is the sequential spine the whole project hangs off, and it's also where all four ⚠️ HUMAN VERIFY tasks live. Backend (T13–T17) can start as soon as T10 exists; frontend (T18–T23) can start against the OpenAPI contract as soon as T13 exists, in parallel with T14–T17 — this is the fork point where a 4–6 person team gets real parallelism. Everything converges at T24, which needs the full frontend working, and T27, which needs literally everything.

---

## 5. Recommended Repository / Module Structure

```
aegis-loop/
├── README.md                        # T1 — how to run both halves locally
├── .gitignore                       # T1
├── data/
│   └── aegis.db                     # T2 — built by init_db.py; a checked-in demo
│                                     #      snapshot backs the T17 fallback
├── scripts/
│   └── seed_demo.py                 # T24 — offline seed-search, locked demo seed
├── backend/
│   ├── requirements.txt (or pyproject.toml)   # T1
│   ├── main.py                      # FastAPI app entrypoint + health check (T1)
│   ├── db/
│   │   ├── schema.sql                # T2 — the exact 9-table DDL
│   │   ├── init_db.py                # T2 — idempotent creation
│   │   └── repository.py             # shared read/write helpers (API + orchestrator)
│   ├── environment/
│   │   ├── generator.py              # T3 — cardholders + merchants
│   │   └── mutation.py               # T4 — generate_transaction, 100-action table,
│   │                                  #      TRAINABLE_ACTIONS / HELD_OUT_ACTIONS
│   ├── features/
│   │   └── pipeline.py               # T5 — the 6 named features
│   ├── defense/
│   │   ├── baseline_gbt.py           # T6 — frozen classifier
│   │   ├── autoencoder.py            # T7 — anomaly model
│   │   ├── policy.py                 # T8 — score combiner, named constants
│   │   └── retrain.py                # T11 — periodic full retrain job
│   ├── attacker/
│   │   └── bandit.py                 # T9 — epsilon-greedy bandit
│   ├── orchestrator/
│   │   └── simulation.py             # T10 — round loop + 5-event logging
│   ├── evaluation/
│   │   └── harness.py                # T12 — 30-round offline eval, Adaptation Gain
│   ├── api/
│   │   ├── runs.py                   # T13
│   │   ├── events.py                 # T14
│   │   ├── metrics.py                # T15
│   │   ├── cases.py                  # T16
│   │   └── fallbacks.py              # T17
│   └── models/                       # serialized artifacts, versioned per T11
└── frontend/
    ├── package.json                  # T1
    └── src/
        ├── api/
        │   └── client.ts             # T18 — one typed client, all 4 endpoints
        ├── hooks/
        │   └── usePolling.ts         # T18 — 500ms hook, live screens only
        └── screens/
            ├── ExecutiveOverview/    # T19
            ├── AttackLab/            # T20
            ├── DefenseCenter/        # T21
            ├── CaseInvestigation/    # T22
            └── EvaluationMetrics/    # T23
```

One folder per task-track boundary, one file (or small file group) per task. A session working T9 only ever needs to open `backend/attacker/` plus the `generate_transaction` interface from `backend/environment/mutation.py` — it doesn't need the API layer, the frontend, or the harness in context, which is exactly the scoped-session workflow the backlog's own "how to use this with Antigravity" section calls for.

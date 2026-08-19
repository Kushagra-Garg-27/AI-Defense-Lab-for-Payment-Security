# AEGIS LOOP — Antigravity Build Task Backlog

27 tasks, derived directly from the AEGIS LOOP solution draft. Each task is sized to be one Antigravity agent session — small enough to verify in one sitting, self-contained enough that the agent doesn't need the whole spec to do it correctly.

**v2 note:** T4, T7, T9, T11, T12, and T24 were revised after review caught a real methodological gap in the original spec — the "held-out" attack family wasn't actually held out, because the retraining job (T11) trains on the same live attack log the bandit (T9) draws its evolving strategy from. Fixed by physically partitioning the bandit's action space so a reserved zone is never selectable during the live run, and by making the demo (T24) prove its outcome via seed search over the real algorithm instead of hand-verification alone. T1–T3, T5–T6, T8, T10, T13–T23, and T25–T27 are unchanged — build those first while any further methodology review happens.

## How to use this with Antigravity

- **One task = one fresh agent session.** Don't paste this whole document into one session — copy only that task's "Prompt" block, plus point the agent at the specific files it depends on (listed in "Depends on"). Long sessions degrade; a scoped task with a scoped context window is where Antigravity performs best.
- **Review before you accept.** For every task, actually look at the diff/artifact Antigravity produces before moving to the next task. Tasks marked **⚠️ HUMAN VERIFY** are non-negotiable — do the manual check listed, not just a glance at the UI.
- **Parallelize by track.** With a 4–6 person team you can run multiple Antigravity sessions at once, one per person, across tracks. The dependency column tells you what must exist first.
- **Build against contracts, not against each other.** Backend and frontend tracks can start in parallel once the API contracts (Phase 4) exist as an OpenAPI spec — frontend can build against the auto-generated `/docs` schema before the real data pipeline is finished.

### Task map

| ID | Task | Track | Roadmap day | Depends on |
|---|---|---|---|---|
| T1 | Repo & project scaffolding | Foundation | 1 | — |
| T2 | SQLite schema (9 tables) | Foundation | 1 | T1 |
| T3 | Cardholder & merchant generator | Foundation | 1–2 | T2 |
| T4 | Transaction mutation engine + legit/baseline generators | Foundation | 2–3 | T3 |
| T5 | Feature pipeline (6 features) | Foundation | 3 | T4 |
| T6 | Baseline defense — GBT | ML core | 3–4 | T5 |
| T7 | Anomaly defense — autoencoder | ML core | 3–4 | T5 |
| T8 | Decision policy — score combiner | ML core | 4 | T6, T7 |
| T9 | Red Team bandit agent ⚠️ | ML core | 4–5 | T4, T8 |
| T10 | Simulation orchestrator + 5-event logging | ML core | 5–6 | T9 |
| T11 | Retraining job ⚠️ | ML core | 6–7 | T10 |
| T12 | Evaluation harness ⚠️ | ML core | 7 | T11 |
| T13 | FastAPI — `POST/GET /api/runs` | Backend | 1 (stub) → 8 (real) | T10 |
| T14 | `GET /api/runs/{id}/events` | Backend | 8 | T13 |
| T15 | `GET /api/runs/{id}/metrics` | Backend | 8–9 | T12, T13 |
| T16 | `GET /api/cases/{transaction_id}` | Backend | 8–9 | T8, T13 |
| T17 | Failure-handling fallbacks | Backend | 9 | T13–T16 |
| T18 | Frontend scaffolding | Frontend | 8 (against stubs) | T13 (contract) |
| T19 | Screen 1 — Executive Overview | Frontend | 9 | T15, T18 |
| T20 | Screen 2 — Attack Lab | Frontend | 9 | T14, T18 |
| T21 | Screen 3 — Defense Center | Frontend | 9–10 | T15, T16, T18 |
| T22 | Screen 4 — Case Investigation | Frontend | 10 | T16, T20 |
| T23 | Screen 5 — Evaluation & Metrics | Frontend | 10 | T15, T18 |
| T24 | Demo Mode script ⚠️ | Ship | 12 | T10–T23 all working |
| T25 | Experiment Mode | Ship | 11 | T13, T18 |
| T26 | Deployment + local fallback rehearsal | Ship | 11–12 | T24 |
| T27 | End-to-end acceptance run | Ship | 13 | everything |

---

## Foundation track

### T1 — Repo & project scaffolding

**Prompt:**
> Set up a monorepo for a project called "Aegis Loop": a `backend/` Python project (FastAPI, will use scikit-learn/xgboost and PyTorch or scikit-learn `MLPRegressor`, pandas) and a `frontend/` React + TypeScript + Vite project. Add a `data/` directory for a SQLite file and a `scripts/` directory for a future seed script. Include a `.gitignore`, a top-level `README.md` explaining how to run both halves locally, and dependency files (`requirements.txt` or `pyproject.toml` for backend, `package.json` for frontend). Do not add any paid or metered service — everything must run with zero external accounts.

**Acceptance criteria**
- [ ] `backend/` runs a minimal FastAPI app with a health-check route returning 200
- [ ] `frontend/` runs `npm run dev` and serves a blank page with no errors
- [ ] `requirements.txt`/`pyproject.toml` includes fastapi, uvicorn, pandas, numpy, scikit-learn (and xgboost or torch)
- [ ] `package.json` includes react, typescript, vite
- [ ] README has working "how to run" steps for both halves
- [ ] Nothing in the scaffold references a paid tier or requires a credit card

---

### T2 — SQLite schema (9 tables)

**Prompt:**
> Create a SQLite schema for Aegis Loop with exactly these 9 tables and columns — no more, no fewer, no renamed fields:
> ```
> users(id, archetype, median_spend, spend_variance, top_mccs, typical_device_id)
> merchants(id, mcc, name)
> transactions(id, user_id, merchant_id, device_id, amount, timestamp, is_legitimate, attack_family)
> attack_attempts(id, run_id, round, action_params_json, transaction_id, timestamp)
> detection_results(attempt_id, gbt_score, anomaly_score, final_score, decision, ground_truth_label)
> attacker_updates(attempt_id, reward, action_id, updated_q_value, epsilon)
> defense_updates(run_id, round, model_version, precision, recall, f1, metric_delta)
> ```
> Wait — that's 7. Also add `runs(run_id, mode, attack_family, num_rounds, seed, status, current_round)` and `defense_update_triggers(run_id, round, new_training_examples_count)` to support the API contracts and the event log described below. Write this as `schema.sql` plus an idempotent `init_db.py` that creates `data/aegis.db` from it.

**Acceptance criteria**
- [ ] Exactly 9 tables exist, matching the column lists above
- [ ] `python init_db.py` is idempotent (safe to run twice, doesn't error or duplicate)
- [ ] `.schema` output on the created file matches the spec exactly — no extra convenience columns invented

---

### T3 — Cardholder & merchant generator

**Prompt:**
> Build a synthetic entity generator for Aegis Loop. Generate 200 cardholders drawn from 3 archetypes: "frequent small grocery/transit spender," "monthly bill-payer," "occasional big-ticket shopper." Each cardholder gets a UUID id, archetype, median_spend, spend_variance, top_mccs (their top 3 preferred merchant category codes), and typical_device_id. Generate 40 merchants spanning exactly 8 distinct MCCs. Cardholders should average about 2 distinct devices across their eventual transaction history (one typical device plus occasional secondary device use — don't add a `devices` table, this is expressed later through the `device_id` field on transactions). Keep spend magnitudes loosely plausible against public, non-proprietary consumer-spending figures — document your assumptions in code comments, don't fabricate precision you don't have. No real PII, no real card-number-shaped values anywhere.

**Acceptance criteria**
- [ ] `users` table has 200 rows across exactly the 3 named archetypes
- [ ] `merchants` table has 40 rows spanning exactly 8 distinct MCC values
- [ ] Every user has a `typical_device_id`; parameter ranges are documented with a one-line rationale in comments
- [ ] No real PII or real-looking PAN values anywhere in generated data

---

### T4 — Transaction mutation engine + legitimate/baseline-attack generators + reserved held-out zone

This is the architectural linchpin — get the interface right here and the bandit (T9) and the held-out evaluation (T12) become trivial reuse instead of duplicated logic. **v2: this task now also enforces genuine held-out separation at the data-structure level, not just by convention.**

**Prompt:**
> Build one reusable function `generate_transaction(user, action_params=None)`.
> - When `action_params` is `None`: produce a **legitimate** transaction — amount sampled from Gaussian(user.median_spend, user.spend_variance), timing from a Poisson process matching that cardholder's typical cadence, merchant from their top-3 MCCs, device = their typical_device_id.
> - When `action_params` is provided: produce an **attack** transaction by applying this exact 4-dimensional mutation relative to the cardholder's own profile: amount-deviation bucket (5 levels: −20%/−10%/0/+10%/+20% of median spend), inter-transaction interval bucket (5 levels, from "matches typical cadence" to "as fast as channel allows"), merchant-category strategy (stay-in-usual-MCCs vs rotate-across-MCCs), device-consistency strategy (reuse known device vs new device each time). That's 5×5×2×2 = 100 possible discrete `action_params` combinations. Enumerate them explicitly as a lookup, indexed 0–99, so later components can reference actions by index.
> Then **partition the 100 actions into two disjoint sets**:
> - `TRAINABLE_ACTIONS` (85 actions): everything except the reserved zone below.
> - `HELD_OUT_ACTIONS` (15 actions, reserved): every action where amount-deviation ∈ {−10%, 0, +10%} AND merchant-category strategy = stay-in-usual-MCCs AND device-consistency = reuse-known-device (all 5 interval buckets included) — this is the exact "cardholder mimicry" profile from Phase 1/2 of the source spec. These 15 indices must be excluded from every live simulation round; only the T12 evaluation task is permitted to generate transactions using them.
> Then build a **baseline (non-adaptive) attack generator**: calls `generate_transaction` with one FIXED `action_params` tuple from `TRAINABLE_ACTIONS` representing "large one-off purchase at unfamiliar merchant from a new device" (the extreme end of each dimension) — always the same tuple, never varying. Use this to populate `transactions` with `attack_family='baseline'` rows, and legitimate calls to populate `is_legitimate=True` rows.
> This is the only place transaction-generation logic should live — the Red Team bandit (T9) will call this same function with its own chosen action from `TRAINABLE_ACTIONS` only, not a separate code path, and can never select from `HELD_OUT_ACTIONS`.

**Acceptance criteria**
- [ ] One shared `generate_transaction` function exists; nothing else in the codebase generates a transaction independently
- [ ] The 100-action lookup table is explicit and indexable (action 0–99), matching the 5×5×2×2 spec exactly
- [ ] `TRAINABLE_ACTIONS` (85) and `HELD_OUT_ACTIONS` (15) are disjoint, exported constants — not recomputed differently in different modules
- [ ] Legitimate transactions use Gaussian amount noise + Poisson timing tied to the specific cardholder's own profile, not a global distribution
- [ ] Baseline attack generator always uses the same fixed `action_params`, drawn from `TRAINABLE_ACTIONS` — verify by generating 50 baseline-attack rows and confirming all 50 share identical action parameters
- [ ] Generating 1,000 legitimate + 200 baseline-attack transactions completes in under 5 seconds on CPU

---

### T5 — Feature pipeline (6 features)

**Prompt:**
> Build a feature-computation module producing exactly these 6 features per transaction, computed only from the `transactions` table (a rolling window over the same table — no external enrichment):
> 1. amount-vs-cardholder-median ratio
> 2. inter-transaction time delta vs. cardholder's rolling median cadence
> 3. merchant-category match against cardholder's top-5 historical MCCs (binary)
> 4. device-id seen-before-for-this-cardholder (binary)
> 5. rolling 24h transaction count for the account
> 6. rolling 24h total amount for the account
> Write unit tests with at least 3 hand-computed example transactions where you verify the feature values by hand first, then assert the code matches.

**Acceptance criteria**
- [ ] Exactly these 6 named features are produced per transaction, no more
- [ ] At least 3 unit tests exist with independently hand-computed expected values, and they pass
- [ ] Runs correctly using only the `transactions` table — no other table is queried

---

## ML core track

### T6 — Baseline defense (GBT classifier)

**Prompt:**
> Train a Gradient Boosted Trees classifier (`sklearn.ensemble.GradientBoostingClassifier` or `xgboost`) on the 6 features from the feature pipeline, using labeled legitimate vs. baseline-attack transactions only — not held-out data, not any adaptive-round data. Output is `gbt_score` (predicted probability of being an attack). Serialize the trained model to disk. This model is the "Baseline Defense" and must never be retrained anywhere else in the codebase — that's the whole point of the baseline/adaptive comparison in evaluation.

**Acceptance criteria**
- [ ] Training script produces a serialized model artifact
- [ ] `predict_proba` runs on the 6 pipeline features and returns a `gbt_score`
- [ ] Actual precision/recall/F1 on a held-out validation split is reported (real numbers from the real run — do not invent a target number)
- [ ] Grep the codebase: no call site outside this training script ever retrains this baseline model

---

### T7 — Anomaly defense (autoencoder)

**Prompt:**
> Build a small autoencoder (~6 input / 3 hidden / 6 output dense layers) using PyTorch (CPU) or `sklearn.neural_network.MLPRegressor` as an autoencoder, trained **only on legitimate transactions'** 6 pipeline features. Output `anomaly_score` = a normalized reconstruction error (normalize to roughly [0,1], e.g. min-max or percentile-based over a validation set) so it's on a comparable scale to `gbt_score` before they get combined later.
> **v2 addition:** also generate a small preview batch of transactions from `HELD_OUT_ACTIONS` (T4) purely for an early sanity read — this is not the authoritative held-out evaluation (that's T12, on the real 30-round run), just a fast signal for whether the anomaly approach is even in the right neighborhood before you build the rest of the pipeline on top of it.

**Acceptance criteria**
- [ ] Trains without a GPU in under ~1 minute on a few thousand rows
- [ ] `anomaly_score` output is normalized to a [0,1]-ish range, with the normalization method documented
- [ ] Sanity check: average `anomaly_score` on a held-out legitimate sample is lower than on a batch of baseline-attack samples (report the actual numbers)
- [ ] Preview check: average `anomaly_score` on the `HELD_OUT_ACTIONS` preview batch is reported honestly alongside the other two — if it's roughly indistinguishable from the legitimate sample, that's a real early warning to note, not a result to bury

---

### T8 — Decision policy (score combiner)

**Prompt:**
> Implement the exact decision policy: `final_score = 0.6 × gbt_score + 0.4 × normalized_anomaly_score`. Thresholds: `final_score < 0.4 → allow`, `0.4 ≤ final_score < 0.75 → review`, `final_score ≥ 0.75 → block`. These weights and thresholds are fixed constants — define them once, named, in a single config location, not scattered as magic numbers. They are set from the baseline evaluation run and are not tuned live.

**Acceptance criteria**
- [ ] One function takes a transaction id and returns `{gbt_score, anomaly_score, final_score, decision}`
- [ ] Unit tests confirm exact boundary behavior at `final_score = 0.4` and `final_score = 0.75`
- [ ] The 0.6/0.4 weights and 0.4/0.75 thresholds exist as named constants in exactly one place

---

### T9 — Red Team bandit agent ⚠️ HUMAN VERIFY

**Prompt:**
> Implement an epsilon-greedy multi-armed bandit over **only the 85 `TRAINABLE_ACTIONS`** from T4 — the 15 `HELD_OUT_ACTIONS` must be structurally unreachable, not just avoided by convention. State = this run's own history of (action used, detected-or-not) pairs. ε starts at 0.3, decays by 0.02 per round to a floor of 0.05. After every attempt: `Q(a) ← Q(a) + α·(reward − Q(a))`, α = 0.1. Reward = 1 if the attempt was NOT blocked (decision = allow or review-but-not-blocked), 0 if blocked. Next action = argmax Q(a) with probability 1−ε, else a uniformly random action **drawn only from `TRAINABLE_ACTIONS`**. This must call the exact same `generate_transaction(user, action_params)` function from T4 with its chosen action — do not build a second attack-generation path.

**Acceptance criteria**
- [ ] Q-table has exactly 85 entries — one per `TRAINABLE_ACTIONS` index, not 100
- [ ] An explicit test confirms no action from `HELD_OUT_ACTIONS` is ever returned by argmax or the random-exploration branch, across at least 1,000 sampled calls
- [ ] Over a multi-round run, logged ε decreases each round from 0.3 toward the 0.05 floor at exactly 0.02/round
- [ ] Q(a) update matches the formula exactly — hand-verify one action across 2 consecutive rounds
- [ ] Action distribution measurably shifts over rounds: print/plot the top-5 chosen actions in round 1 vs. round 20 and confirm they differ

**⚠️ Before trusting this component:** manually recompute Q(a) by hand for one action over 2 rounds and compare to the code's output. This is the mechanism the entire "adaptive attacker" and "Adaptation Gain" claim rests on — a subtly wrong update rule here invalidates the whole evaluation downstream.

---

### T10 — Simulation orchestrator + five-event logging

**Prompt:**
> Build the round-based simulation loop implementing ATTACK → SIMULATE → DEFENSE → RESULTS → ATTACKER-LEARNS → DEFENSE-ADAPTS. Every round must write rows to exactly these 5 event types, with these exact fields, and nothing should be tracked only in memory:
> ```
> AttackAttempt       { attempt_id, run_id, round, action_params, transaction_id, timestamp }
> DetectionResult      { attempt_id, gbt_score, anomaly_score, final_score, decision, ground_truth_label }
> AttackerUpdate       { attempt_id, reward, action_id, updated_Q_value, epsilon_at_time }
> DefenseUpdateTrigger { run_id, round, new_training_examples_count }
> DefenseUpdate         { run_id, round, model_version, precision, recall, f1, metric_delta_vs_prev_version }
> ```
> If it isn't a row in one of these tables, it didn't happen — no side-channel state that isn't logged.

**Acceptance criteria**
- [ ] Running N rounds produces exactly N rows in `attack_attempts`, N in `detection_results`, N in `attacker_updates`
- [ ] Every field in each of the 5 schemas is populated — no NULLs where the spec defines a value
- [ ] Spot-check: pick one arrow in the ATTACK→...→DEFENSE-ADAPTS loop and confirm it maps to exactly one row in exactly one table

---

### T11 — Retraining job ⚠️ HUMAN VERIFY

**Prompt:**
> Every 5 rounds, fully retrain (from scratch, not incrementally) both the GBT and the autoencoder on the cumulative log of this run's attack attempts (labeled by ground truth, since it's synthetic) plus the original legitimate/baseline-attack training set. Write a new `model_version` and a `DefenseUpdate` row with real precision/recall/f1 and `metric_delta_vs_prev_version` computed as an actual difference between two measured F1 scores — never hardcoded. If training throws or times out, the previous model version must stay live, `DefenseUpdate.status = 'failed'` gets logged, and nothing crashes.

**Acceptance criteria**
- [ ] Retrain triggers at exactly rounds 5, 10, 15, 20, 25, 30 — no off-by-one
- [ ] Each retrain produces a distinct `model_version` from the previous one
- [ ] `metric_delta_vs_prev_version` is a computed difference, never a constant
- [ ] Forcing an exception in the training function confirms: previous model stays live, `status='failed'` is logged, the run doesn't crash
- [ ] **v2:** an explicit assertion in the retraining code (not just a manual check) confirms zero rows in the retrain's training set have an `action_id` from `HELD_OUT_ACTIONS` — this is what actually makes the T12 held-out evaluation valid; if this assertion can fail silently, the whole "unseen attack" claim is unverified

**⚠️ Before demo day:** manually trace one specific attack pattern that evaded detection in an early round and confirm it gets caught in a later round *specifically because of a retrain* — not because of unrelated randomness. The source spec calls this "the one mechanism that must work exceptionally well." Treat any failure to reproduce it as a blocking bug.

---

### T12 — Evaluation harness ⚠️ HUMAN VERIFY

**Prompt:**
> Run a full N=30-round experiment-mode simulation (not the 10-round demo), using the bandit restricted to `TRAINABLE_ACTIONS` as built in T9. Compute Baseline Defense (frozen, from T6/T7) vs. Adaptive Defense (post-retrain state, from T11) against 3 conditions:
> (a) known/baseline-family attacks,
> (b) the Red Team's own evolved strategies across the full 30-round run (all from `TRAINABLE_ACTIONS`),
> (c) a **held-out family** — generate FRESH transactions using `HELD_OUT_ACTIONS` (T4's reserved 15-action zone) via T4's mutation engine. **v2: this replaces the earlier "converged bandit distribution" definition**, which was not actually held out since the retraining job trains on the live attack log the bandit itself produces. Because `HELD_OUT_ACTIONS` is structurally unreachable by the bandit (T9) and asserted-absent from every retrain's training data (T11), these transactions are genuinely never seen by either model before this evaluation step.
> Compute Precision/Recall/F1/FPR for each of the 5 (Defense × Condition) combinations, producing this exact table:
> | Defense | Condition | Precision | Recall | F1 | FPR |
> |---|---|---|---|---|---|
> | Baseline (static) | Known attacks | | | | |
> | Baseline (static) | Held-out family | | | | |
> | Adaptive | Known attacks | | | | |
> | Adaptive | Evolved attacker strategies | | | | |
> | Adaptive | Held-out family | | | | |
> `Adaptation Gain = F1(Adaptive Defense, held-out family, round 30) − F1(Baseline Defense, held-out family)`, computed via this exact formula, not approximated.
> **This result is not assumed to be positive.** If Adaptation Gain comes out ≤ 0, that is a valid, reportable finding about the limits of the anomaly-score approach — do not adjust weights, thresholds, or training data after the fact to force a positive number. Report whatever the harness actually computes.

**Acceptance criteria**
- [ ] Produces exactly this 5-row table with real computed numbers — zero `(measured)` placeholders remaining anywhere
- [ ] An explicit assertion/test proves zero overlap between held-out transactions (from `HELD_OUT_ACTIONS`) and every training set used anywhere in the pipeline, for both models
- [ ] Adaptation Gain is computed via the exact formula above
- [ ] **v2:** the harness's output and any downstream doc/screen displaying it treats a negative or ~zero Adaptation Gain as a valid outcome — no code path silently reruns, reweights, or filters the evaluation until the number turns positive

**⚠️ Before this number goes anywhere near a deck or demo screen:** manually re-derive the Adaptation Gain from the raw `detection_results`/`attacker_updates` logs (spreadsheet or notebook is fine) and confirm it matches the harness output. A fabricated or miscomputed metric here directly violates the project's own "no fake metrics" rule — this is the single highest-stakes number in the whole submission. If the honest result is a weak or negative gain, that becomes the finding: report it, and frame the pitch around the measured arms race itself rather than an assumed win.

---

## Backend track

### T13 — FastAPI: `POST /api/runs`, `GET /api/runs/{run_id}`

**Prompt:**
> Build FastAPI endpoints, in-process (no microservices), reading/writing SQLite directly and calling the T10 orchestrator:
> - `POST /api/runs` — body `{mode: "demo"|"experiment", attack_family: "baseline"|"held_out", num_rounds: int, seed: int}` → `{run_id, status: "queued"}`, status 201; malformed body → 400.
> - `GET /api/runs/{run_id}` — → `{run_id, status, current_round, total_rounds}`, 200; unknown id → 404.

**Acceptance criteria**
- [ ] Valid `POST /api/runs` returns 201 with a real `run_id`
- [ ] Missing/invalid field in the body returns 400
- [ ] `GET /api/runs/{run_id}` for a real run returns correct live status; unknown id returns 404
- [ ] Auto-generated `/docs` (OpenAPI) matches these field names exactly

---

### T14 — `GET /api/runs/{run_id}/events`

**Prompt:**
> Implement cursor-based event polling: `GET /api/runs/{run_id}/events?since={cursor}` → `{events: [...], next_cursor}`. The frontend will poll this every 500ms during a live run — no websockets.
**Acceptance criteria**
- [ ] Repeated polling using the returned `next_cursor` never returns a duplicate event and never skips one (verify against actual row counts from T10)
- [ ] Polling before any events exist returns an empty array, not an error
- [ ] Unknown `run_id` returns 404
---
### T15 — `GET /api/runs/{run_id}/metrics`
**Prompt:**
> Implement `GET /api/runs/{run_id}/metrics` → `{baseline: {...}, adaptive: {...}, held_out: {...}, adaptation_gain}`, sourced directly from T12's evaluation harness output for that run — do not recompute metrics independently inside this endpoint.

**Acceptance criteria**
- [ ] Returned numbers exactly match T12's harness output for the same `run_id` — no second, divergent computation path
- [ ] Before evaluation has run for that `run_id`, response clearly distinguishes "not yet evaluated" from "run doesn't exist" (404 only for the latter)

---

### T16 — `GET /api/cases/{transaction_id}`

**Prompt:**
> Implement `GET /api/cases/{transaction_id}` → `{transaction, features, gbt_score, anomaly_score, final_score, decision, top_contributing_features}`. `top_contributing_features` must come from the GBT model's real feature importances for that specific prediction, not a static ranking.

**Acceptance criteria**
- [ ] Response includes exactly the 6 named features from T5, matching stored/computed values
- [ ] `top_contributing_features` changes appropriately across different transactions (proving it's real, not static)
- [ ] Unknown `transaction_id` returns 404

---

### T17 — Failure-handling fallbacks

**Prompt:**
> Implement these 4 fallback behaviors exactly:
> 1. SQLite file locked/corrupted → serve cached last-known-good API responses instead of erroring; Demo Mode ships a pre-generated, checked-in `.db` snapshot as backup.
> 2. Retrain job throws/times out → previous model version stays live; `DefenseUpdate.status='failed'`; UI shows "adaptation paused," not a crash.
> 3. Hosted backend cold-start/sleep → frontend shows a "waking up" state on first request.
> 4. One frontend poll fails → silent retry on the next interval, no error toast for a single missed poll.

**Acceptance criteria**
- [ ] Each of the 4 failure modes is manually reproduced (rename the db file, force an exception in retrain, simulate a slow first request, drop one poll) and the documented fallback — not a generic 500 or crash — is confirmed to trigger

---

## Frontend track

### T18 — Frontend scaffolding

**Prompt:**
> Build the React + TypeScript + Vite shell: navigation for exactly 5 screens (Executive Overview, Attack Lab / Live Simulation, Defense Center, Case Investigation, Evaluation & Metrics), one shared typed API client wrapping all 5 backend endpoints, and a reusable 500ms polling hook for use only by "live" screens.

**Acceptance criteria**
- [ ] Nav shows exactly these 5 named screens, no more, no fewer
- [ ] One shared API client module exists — no scattered ad hoc `fetch` calls per screen
- [ ] Polling hook is reusable and used only by Executive Overview and Attack Lab (the two screens marked "Live"), not by static screens

---

### T19 — Screen 1: Executive Overview

**Prompt:**
> Build the Executive Overview screen: current run status, headline "Adaptation Gain" number, a round-by-round line chart of attacker evasion rate vs. defense F1. Live during a run, static once finished.

**Acceptance criteria**
- [ ] Displayed Adaptation Gain exactly matches `GET /api/runs/{id}/metrics` — no separate frontend calculation
- [ ] Chart updates as new events arrive during a live run and freezes once status = complete
- [ ] Renders from a real run's live API data — not mocked or hardcoded

---

### T20 — Screen 2: Attack Lab / Live Simulation

**Prompt:**
> Build a scrolling live event feed: each row is one AttackAttempt → DetectionResult pair as it happens, color-coded — caught/blocked in red, evaded/allowed in green.

**Acceptance criteria**
- [ ] Row count matches the actual `attack_attempts` count for the run at any point
- [ ] Color coding correctly reflects the `decision` field (block=red, allow/review-not-blocked=green)
- [ ] Feed is driven by the T14 events endpoint via polling — not a local mock array

---

### T21 — Screen 3: Defense Center

**Prompt:**
> Build the Defense Center screen: current model version, decision thresholds (0.4 / 0.75), GBT feature importances as a bar chart, detection rate broken out by attack family (baseline vs. held-out). Refreshes after each DefenseUpdate.

**Acceptance criteria**
- [ ] Feature-importance bars pull real importances from the current model version — not a static image or hardcoded array
- [ ] Manually trigger one DefenseUpdate and confirm the screen visibly updates (new version number, new bars) exactly then, not on a delay or never

---

### T22 — Screen 4: Case Investigation

**Prompt:**
> Build the Case Investigation screen: clicking any transaction on the Attack Lab feed opens this screen showing its 6 feature values, GBT/anomaly/final score breakdown, and decision. Static, on-click.

**Acceptance criteria**
- [ ] Clicking a row on Attack Lab correctly opens this screen pre-filled with that transaction's real data from `GET /api/cases/{id}`
- [ ] All 6 named features are visible and correctly labeled
- [ ] No transaction shows placeholder/"N/A" for a field the backend actually returns

---

### T23 — Screen 5: Evaluation & Metrics

**Prompt:**
> Build the Evaluation & Metrics screen: the 5-row baseline-vs-adaptive comparison table from the evaluation harness, with the Adaptation Gain formula displayed as text next to the value — not just the number alone.

**Acceptance criteria**
- [ ] Table has exactly the 5 rows/conditions from T12, populated with real numbers from `GET /api/runs/{id}/metrics`
- [ ] The formula text `F1(Adaptive, held-out, round 30) − F1(Baseline, held-out)` is visibly shown next to the Adaptation Gain value

---

## Ship track

### T24 — Demo Mode script ⚠️ HUMAN VERIFY

**Prompt:**
> Build `python seed_demo.py`, num_rounds=10, attack_family switches to `held_out` for the back half. Must regenerate a value-identical event log every time it's run for a given seed — no unseeded randomness anywhere in this path.
> **v2 — do not assume seed=42 or any other fixed seed will produce the desired story, and do not special-case the simulation logic to force it.** Instead: run the unmodified production simulation across a batch of candidate seeds (e.g. 1–50), and programmatically check each run's real event log for a seed where an attack attempt evades detection by round ≤ 6, a retrain fires, and that same action pattern is then blocked by round 8–9 — purely as an emergent property of the real bandit + retrain algorithm. Lock in the first seed that satisfies this as the official Demo Mode seed, and record which seed and the search process in a code comment. The simulation/decision code itself must contain no branch that checks "is this the demo run" anywhere.
> Implement this exact 8-scene script against whichever seed passes the search, where each scene's backend event must actually fire, not be narrated:
> 1. "Here's a normal day of transactions." → legitimate transactions already seeded, shown on load.
> 2. "Now we activate the Red Team." → first AttackAttempt fires.
> 3. "Round 1: the naive attack gets caught immediately." → `DetectionResult{decision: block}`.
> 4. "The attacker updates its strategy." → `AttackerUpdate` fires, "Q-value updated" indicator shown.
> 5. "By round 5, it's found a pattern that slips through." → `DetectionResult{decision: allow}` for a mimicry-style action; evasion-rate line ticks up.
> 6. "Every 5 rounds, our defense retrains." → `DefenseUpdate` fires; new model version + updated feature importances shown.
> 7. "Round 8: the same evasive strategy now gets caught." → that same action pattern now returns `DetectionResult{decision: block}`.
> 8. "Here's the number that matters." → Evaluation & Metrics screen opens with Adaptation Gain.
> Target total runtime: ~4 minutes.

**Acceptance criteria**
- [ ] Running `seed_demo.py` twice on the locked-in seed produces value-identical event logs both times
- [ ] Scene 6→7 retrain-then-catch is confirmed by hand: identify the specific `action_params` that evaded in an earlier round and verify the log shows that same pattern blocked afterward
- [ ] **v2:** a written or printed record of the seed-search process exists (which seeds were tried, which passed, why the chosen one was selected) — the outcome traces back to real algorithm behavior, not a single assumed seed
- [ ] **v2:** code review confirms zero conditional logic anywhere in the simulation, bandit, or retraining code that special-cases "is this a demo run" — the demo uses the identical production code path as Experiment Mode, differing only in seed and initial data
- [ ] Full run completes in ~4 minutes on a normal laptop

**⚠️ Rehearse this at least twice end-to-end on the actual demo machine (or exact hosting) before presenting.** This is called out in the source spec as the single mechanism the whole pitch depends on. If no seed in a reasonably sized search produces the evade→retrain→catch pattern naturally, that's a signal to revisit T9/T11's parameters (α, ε schedule, retrain frequency) rather than to hardcode the outcome — treat it as a blocking design issue, not a scripting problem.

---

### T25 — Experiment Mode

**Prompt:**
> Add a separate menu option that launches `POST /api/runs {mode: "experiment", ...}` with user-chosen `num_rounds`/`seed`/`attack_family`. Explicitly label it "not the judged walkthrough" in the UI.

**Acceptance criteria**
- [ ] "Not the judged walkthrough" (or equivalent) label is visible whenever Experiment Mode is active
- [ ] Different seeds genuinely produce different event logs, confirming it uses live (non-seeded-demo) randomness, unlike T24

---

### T26 — Deployment + local fallback rehearsal

**Prompt:**
> Deploy frontend to Vercel or Netlify free tier. Deploy backend to Render, Railway, or Hugging Face Spaces free tier — test which is most reliable and use that one. Confirm a fully working local-laptop fallback exists and is rehearsed, independent of any hosted service.

**Acceptance criteria**
- [ ] A fresh browser session against the deployed URL (not localhost) can launch Demo Mode and see all 5 screens update with real data
- [ ] The identical Demo Mode run also works fully offline/local, rehearsed as Plan B
- [ ] No deployment step required a credit card or paid tier

---

### T27 — End-to-end acceptance run

**Prompt:**
> Run the finished build through this literal checklist and report pass/fail on each — this is the project's own definition of done, not a suggestion.

**Acceptance criteria (all must be "confirmed," not "assumed")**
- [ ] A generic fraud classifier could NOT satisfy this system — the bandit and the scheduled retraining job are both present and both logged
- [ ] The attacker is demonstrably adaptive — `attacker_updates` shows real Q-value shifts round over round
- [ ] Every claimed AI capability (GBT, autoencoder, bandit) has a stated and verifiable model/input/output/evaluation in the running system
- [ ] Demo Mode has zero live-randomness or external-API dependency in the judged path
- [ ] No component exceeds the MVP scope — Graph/GNN, Kafka, and live-LLM calls are absent from the build entirely
- [ ] The "unseen attack" claim has a real held-out evaluation with real, harness-computed numbers — nothing fabricated

---

## Reminder on the flagged tasks

T9 (bandit), T11 (retraining job), T12 (evaluation harness), and T24 (demo script) are where a plausible-looking but subtly wrong output does the most damage — they're also exactly the parts of the pitch judges will probe hardest. Antigravity can write all of them; budget real human time to hand-verify the math in these four specifically, not just confirm the UI looks right.

**v2 addition:** the held-out attack family is now enforced structurally (a reserved 15-action zone the bandit can never select and the retraining job asserts is never present in its training data), not by convention. Before building T6 onward, confirm the team agrees on this fix — it changes what "held-out" means in the pitch, and it means the Adaptation Gain number might legitimately come out weak or negative, which should be reported honestly rather than engineered around. Build T1–T5 now; they're unaffected by this discussion.

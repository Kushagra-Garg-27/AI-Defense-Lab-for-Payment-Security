-- Aegis Loop — SQLite Schema (9 tables)
-- Run via: python scripts/init_db.py

CREATE TABLE IF NOT EXISTS users (
    id                 TEXT PRIMARY KEY,
    archetype          TEXT,
    median_spend       REAL,
    spend_variance     REAL,
    top_mccs           TEXT,
    typical_device_id  TEXT
);

CREATE TABLE IF NOT EXISTS merchants (
    id   TEXT PRIMARY KEY,
    mcc  TEXT,
    name TEXT
);

CREATE TABLE IF NOT EXISTS transactions (
    id            TEXT PRIMARY KEY,
    user_id       TEXT,
    merchant_id   TEXT,
    device_id     TEXT,
    amount        REAL,
    timestamp     TEXT,
    is_legitimate INTEGER,
    attack_family TEXT
);

CREATE TABLE IF NOT EXISTS runs (
    run_id        TEXT PRIMARY KEY,
    mode          TEXT,
    attack_family TEXT,
    num_rounds    INTEGER,
    seed          INTEGER,
    status        TEXT,
    current_round INTEGER
);

CREATE TABLE IF NOT EXISTS attack_attempts (
    id                TEXT PRIMARY KEY,
    run_id            TEXT,
    round             INTEGER,
    action_params_json TEXT,
    transaction_id    TEXT,
    timestamp         TEXT
);

CREATE TABLE IF NOT EXISTS detection_results (
    attempt_id         TEXT PRIMARY KEY,
    gbt_score          REAL,
    anomaly_score      REAL,
    final_score        REAL,
    decision           TEXT,
    ground_truth_label TEXT
);

CREATE TABLE IF NOT EXISTS attacker_updates (
    attempt_id      TEXT PRIMARY KEY,
    reward          REAL,
    action_id       INTEGER,
    updated_q_value REAL,
    epsilon         REAL
);

CREATE TABLE IF NOT EXISTS defense_updates (
    run_id        TEXT,
    round         INTEGER,
    model_version TEXT,
    precision     REAL,
    recall        REAL,
    f1            REAL,
    metric_delta  REAL,
    PRIMARY KEY (run_id, round)
);

CREATE TABLE IF NOT EXISTS defense_update_triggers (
    run_id                     TEXT,
    round                      INTEGER,
    new_training_examples_count INTEGER,
    PRIMARY KEY (run_id, round)
);

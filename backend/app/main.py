"""
Aegis Loop — Backend Application

FastAPI server providing ML-powered transaction risk scoring and simulation orchestration.
Includes T17 Failure-Handling Fallbacks (resilient SQLite failover, response caching, adaptation status).
"""

import os
os.environ["OMP_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"
os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["VECLIB_MAXIMUM_THREADS"] = "1"
os.environ["NUMEXPR_NUM_THREADS"] = "1"

import sys
import asyncio
import json
import logging
import pathlib
import sqlite3
import uuid
from enum import Enum
from typing import Any, Literal

from fastapi import BackgroundTasks, FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import numpy as np
from pydantic import BaseModel, Field

from backend.app.orchestrator import SimulationOrchestrator
from backend.app.harness import EvaluationHarness
from backend.app.defense import explain_gbt_prediction
from backend.app.features import FEATURE_NAMES, compute_features
from backend.app.policy import score_transaction_object
from backend.app.cache import get_resilient_db_connection, response_cache
from scripts.train_baseline_gbt import load_merchant_mcc_map

logger = logging.getLogger(__name__)

_ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
_DEFAULT_DB_PATH = _ROOT / "data" / "aegis.db"

from contextlib import asynccontextmanager

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize DB pragmas and silence benign Windows Proactor socket shutdown."""
    if _DEFAULT_DB_PATH.exists():
        try:
            conn = sqlite3.connect(str(_DEFAULT_DB_PATH), timeout=30.0)
            conn.execute("PRAGMA journal_mode=WAL;")
            conn.execute("PRAGMA busy_timeout = 30000;")
            conn.execute("PRAGMA synchronous = NORMAL;")
            # Reconcile any orphaned runs from a previous server restart
            conn.execute("UPDATE runs SET status = 'failed' WHERE status IN ('running', 'queued')")
            conn.commit()
            conn.close()
        except Exception as e:
            logger.warning(f"Database lifespan initialization warning: {e}")

    if sys.platform == "win32":
        try:
            loop = asyncio.get_running_loop()
            original_handler = loop.get_exception_handler()

            def custom_handler(loop: asyncio.AbstractEventLoop, context: dict[str, Any]) -> None:
                exc = context.get("exception")
                if isinstance(exc, ConnectionResetError) and getattr(exc, "winerror", None) == 10054:
                    return
                if original_handler:
                    original_handler(loop, context)
                else:
                    loop.default_exception_handler(context)

            loop.set_exception_handler(custom_handler)
        except Exception:
            pass
    yield

app = FastAPI(
    title="Aegis Loop",
    description="ML-powered transaction risk scoring and simulation API",
    version="0.1.0",
    lifespan=lifespan,
)

# Allow the Vite dev server to call the API
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ═══════════════════════════════════════════════════════════════════════════
# Request Validation Error Handling (Enforces HTTP 400 for Malformed Body)
# ═══════════════════════════════════════════════════════════════════════════

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Return HTTP 400 for malformed or missing fields in request body."""
    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content={"detail": exc.errors()},
    )


# ═══════════════════════════════════════════════════════════════════════════
# Pydantic Schemas (Exact API Contracts)
# ═══════════════════════════════════════════════════════════════════════════

class RunMode(str, Enum):
    demo = "demo"
    experiment = "experiment"


class AttackFamily(str, Enum):
    baseline = "baseline"
    held_out = "held_out"


class CreateRunRequest(BaseModel):
    mode: RunMode = Field(..., description="Run mode: 'demo' or 'experiment'")
    attack_family: AttackFamily = Field(..., description="Attack family: 'baseline' or 'held_out'")
    num_rounds: int = Field(..., gt=0, description="Number of simulation rounds")
    seed: int = Field(..., description="Random seed")


class CreateRunResponse(BaseModel):
    run_id: str
    status: str


class GetRunResponse(BaseModel):
    run_id: str
    status: str
    current_round: int
    total_rounds: int
    adaptation_status: str = "active"
    mode: str | None = None
    attack_family: str | None = None
    seed: int | None = None


class DefenseUpdateInfo(BaseModel):
    model_version: str
    precision: float
    recall: float
    f1: float
    metric_delta: float


class RunEvent(BaseModel):
    attempt_id: str
    run_id: str
    round: int
    timestamp: str
    transaction_id: str
    user_id: str
    amount: float
    action_id: int
    action_params: dict[str, Any]
    gbt_score: float
    anomaly_score: float
    final_score: float
    decision: str
    ground_truth_label: str | int
    reward: float
    updated_q_value: float
    epsilon: float
    defense_update: DefenseUpdateInfo | None = None


class EventsResponse(BaseModel):
    events: list[RunEvent]
    next_cursor: str
    adaptation_status: str = "active"


class MetricValues(BaseModel):
    precision: float
    recall: float
    f1: float
    fpr: float


class TableRow(BaseModel):
    defense: str
    condition: str
    precision: float
    recall: float
    f1: float
    fpr: float


class BaselineMetrics(BaseModel):
    known_attacks: MetricValues
    held_out_family: MetricValues


class AdaptiveMetrics(BaseModel):
    known_attacks: MetricValues
    evolved_attacker_strategies: MetricValues
    held_out_family: MetricValues


class HeldOutSummary(BaseModel):
    baseline_f1: float
    adaptive_f1: float
    adaptation_gain: float


class RunMetricsResponse(BaseModel):
    run_id: str
    status: str
    evaluated: bool
    adaptation_status: str = "active"
    adaptation_gain: float | None = None
    formula: str | None = None
    f1_adaptive_held_out: float | None = None
    f1_baseline_held_out: float | None = None
    baseline: BaselineMetrics | None = None
    adaptive: AdaptiveMetrics | None = None
    held_out: HeldOutSummary | None = None
    table_rows: list[TableRow] | None = None
    detail: str | None = None


class TransactionDetail(BaseModel):
    id: str
    user_id: str
    merchant_id: str
    device_id: str
    amount: float
    timestamp: str
    is_legitimate: int | bool
    attack_family: str | None = None


class FeatureMap(BaseModel):
    amount_vs_median_ratio: float
    time_delta_vs_median_cadence: float
    mcc_match_top5: int | float
    device_seen_before: int | float
    rolling_24h_count: int | float
    rolling_24h_amount: float


class FeatureContribution(BaseModel):
    feature: str
    value: float
    contribution: float
    relative_importance: float


class CaseDetailResponse(BaseModel):
    transaction: TransactionDetail
    features: FeatureMap
    gbt_score: float
    anomaly_score: float
    final_score: float
    decision: str
    top_contributing_features: list[FeatureContribution]


# ═══════════════════════════════════════════════════════════════════════════
# Background Task Runner
# ═══════════════════════════════════════════════════════════════════════════

def _run_simulation_task(
    run_id: str,
    mode: str,
    attack_family: str,
    num_rounds: int,
    seed: int,
    db_path: pathlib.Path = _DEFAULT_DB_PATH,
) -> None:
    """Execute the simulation in-process via the orchestrator."""
    try:
        orchestrator = SimulationOrchestrator(db_path=db_path)
        orchestrator.run_simulation(
            run_id=run_id,
            mode=mode,
            attack_family=attack_family,
            num_rounds=num_rounds,
            seed=seed,
        )
    except Exception as exc:
        logger.exception(f"Simulation run {run_id} failed with error: {exc}")
        try:
            conn = sqlite3.connect(str(db_path), timeout=30.0)
            conn.execute("PRAGMA busy_timeout = 30000;")
            conn.execute("UPDATE runs SET status = 'failed' WHERE run_id = ?", (run_id,))
            conn.commit()
            conn.close()
        except Exception as db_err:
            logger.error(f"Failed to record run {run_id} failure status: {db_err}")


# ═══════════════════════════════════════════════════════════════════════════
# API Routes
# ═══════════════════════════════════════════════════════════════════════════

@app.get("/health")
async def health_check():
    """Return 200 to confirm the server is alive."""
    return {"status": "ok"}


@app.post(
    "/api/runs",
    response_model=CreateRunResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create and start a simulation run",
)
async def create_run(
    payload: CreateRunRequest,
    background_tasks: BackgroundTasks,
):
    """
    Create a new simulation run and begin execution.
    Returns {run_id, status: 'queued'} with status 201.
    """
    run_id = f"run_{uuid.uuid4().hex[:8]}"

    # Insert initial run row into SQLite database
    conn = get_resilient_db_connection()
    try:
        conn.execute(
            """
            INSERT INTO runs (run_id, mode, attack_family, num_rounds, seed, status, current_round)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                run_id,
                payload.mode.value,
                payload.attack_family.value,
                payload.num_rounds,
                payload.seed,
                "queued",
                0,
            ),
        )
        conn.commit()
    finally:
        conn.close()

    # Enqueue in-process simulation loop
    background_tasks.add_task(
        _run_simulation_task,
        run_id=run_id,
        mode=payload.mode.value,
        attack_family=payload.attack_family.value,
        num_rounds=payload.num_rounds,
        seed=payload.seed,
        db_path=_DEFAULT_DB_PATH,
    )

    return CreateRunResponse(run_id=run_id, status="queued")


@app.get(
    "/api/runs/{run_id}",
    response_model=GetRunResponse,
    summary="Get status of a simulation run",
)
async def get_run(run_id: str):
    """
    Retrieve live status and progress of a simulation run.
    Returns {run_id, status, current_round, total_rounds, adaptation_status}. Unknown ID returns 404.
    Falls back to cached last-known-good response if SQLite is locked/corrupted.
    """
    cache_key = f"run_status_{run_id}"
    try:
        conn = get_resilient_db_connection()
        try:
            row = conn.execute(
                "SELECT run_id, mode, attack_family, seed, status, current_round, num_rounds FROM runs WHERE run_id = ?",
                (run_id,),
            ).fetchone()
            if row is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Run '{run_id}' not found",
                )

            # Check adaptation status from defense updates
            latest_update = conn.execute(
                "SELECT model_version FROM defense_updates WHERE run_id = ? ORDER BY round DESC LIMIT 1",
                (run_id,),
            ).fetchone()

            adaptation_status = "active"
            if latest_update and latest_update["model_version"] == "failed":
                adaptation_status = "adaptation paused"

            resp_data = {
                "run_id": row["run_id"],
                "mode": row["mode"],
                "attack_family": row["attack_family"],
                "seed": row["seed"],
                "status": row["status"],
                "current_round": row["current_round"],
                "total_rounds": row["num_rounds"],
                "adaptation_status": adaptation_status,
            }
            response_cache.set(cache_key, resp_data)
            return GetRunResponse(**resp_data)
        finally:
            conn.close()
    except HTTPException:
        raise
    except Exception as e:
        logger.warning(f"Database access failed for run {run_id}: {e}. Serving cached response.")
        cached = response_cache.get(cache_key)
        if cached is not None:
            return GetRunResponse(**cached)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database temporarily unavailable and no cached state exists.",
        )


@app.get(
    "/api/runs/{run_id}/events",
    response_model=EventsResponse,
    summary="Poll events for a simulation run",
)
async def get_run_events(
    run_id: str,
    since: str | None = None,
):
    """
    Cursor-based event polling: GET /api/runs/{run_id}/events?since={cursor} -> {events: [...], next_cursor}.
    Unknown run_id returns 404. Polling before any events exist returns empty array.
    Falls back to cached last-known-good response if SQLite is locked/corrupted.
    """
    cache_key = f"run_events_{run_id}_{since}"
    cursor_num = 0
    if since is not None and since.strip():
        try:
            cursor_num = int(since.strip())
        except ValueError:
            cursor_num = 0

    try:
        conn = get_resilient_db_connection()
        try:
            # Verify run exists
            run_row = conn.execute(
                "SELECT run_id FROM runs WHERE run_id = ?",
                (run_id,),
            ).fetchone()
            if run_row is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Run '{run_id}' not found",
                )

            # Check adaptation status
            latest_update = conn.execute(
                "SELECT model_version FROM defense_updates WHERE run_id = ? ORDER BY round DESC LIMIT 1",
                (run_id,),
            ).fetchone()
            adaptation_status = "active"
            if latest_update and latest_update["model_version"] == "failed":
                adaptation_status = "adaptation paused"

            # Query events joined across event tables strictly after cursor_num
            query = """
                SELECT 
                    a.id as attempt_id,
                    a.run_id,
                    a.round,
                    a.action_params_json,
                    a.transaction_id,
                    a.timestamp,
                    t.user_id,
                    t.amount,
                    d.gbt_score,
                    d.anomaly_score,
                    d.final_score,
                    d.decision,
                    d.ground_truth_label,
                    u.reward,
                    u.action_id,
                    u.updated_q_value,
                    u.epsilon,
                    du.model_version,
                    du.precision,
                    du.recall,
                    du.f1,
                    du.metric_delta
                FROM attack_attempts a
                JOIN transactions t ON a.transaction_id = t.id
                JOIN detection_results d ON a.id = d.attempt_id
                JOIN attacker_updates u ON a.id = u.attempt_id
                LEFT JOIN defense_updates du ON a.run_id = du.run_id AND a.round = du.round
                WHERE a.run_id = ? AND a.round > ?
                ORDER BY a.round ASC
            """
            rows = conn.execute(query, (run_id, cursor_num)).fetchall()

            events: list[RunEvent] = []
            max_round = cursor_num

            for r in rows:
                max_round = max(max_round, r["round"])
                action_params = json.loads(r["action_params_json"]) if r["action_params_json"] else {}

                defense_update = None
                if r["model_version"] is not None:
                    defense_update = DefenseUpdateInfo(
                        model_version=r["model_version"],
                        precision=round(float(r["precision"]), 4),
                        recall=round(float(r["recall"]), 4),
                        f1=round(float(r["f1"]), 4),
                        metric_delta=round(float(r["metric_delta"]), 4),
                    )

                events.append(
                    RunEvent(
                        attempt_id=r["attempt_id"],
                        run_id=r["run_id"],
                        round=r["round"],
                        timestamp=r["timestamp"],
                        transaction_id=r["transaction_id"],
                        user_id=r["user_id"],
                        amount=round(float(r["amount"]), 2),
                        action_id=r["action_id"],
                        action_params=action_params,
                        gbt_score=round(float(r["gbt_score"]), 4),
                        anomaly_score=round(float(r["anomaly_score"]), 4),
                        final_score=round(float(r["final_score"]), 4),
                        decision=r["decision"],
                        ground_truth_label=r["ground_truth_label"],
                        reward=round(float(r["reward"]), 2),
                        updated_q_value=round(float(r["updated_q_value"]), 4),
                        epsilon=round(float(r["epsilon"]), 4),
                        defense_update=defense_update,
                    )
                )

            resp_data = {
                "events": [e.model_dump() for e in events],
                "next_cursor": str(max_round),
                "adaptation_status": adaptation_status,
            }
            response_cache.set(cache_key, resp_data)
            return EventsResponse(
                events=events,
                next_cursor=str(max_round),
                adaptation_status=adaptation_status,
            )
        finally:
            conn.close()
    except HTTPException:
        raise
    except Exception as e:
        logger.warning(f"Database access failed for events on {run_id}: {e}. Serving cached response.")
        cached = response_cache.get(cache_key)
        if cached is not None:
            return EventsResponse(**cached)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database temporarily unavailable and no cached events exist.",
        )


@app.get(
    "/api/runs/{run_id}/metrics",
    response_model=RunMetricsResponse,
    summary="Get offline evaluation metrics and Adaptation Gain for a run",
)
async def get_run_metrics(run_id: str):
    """
    Retrieve evaluation metrics for a run, sourced directly from T12's evaluation harness.
    Returns 404 only if the run does not exist.
    If the run exists but has not been evaluated, returns {evaluated: false, ...}.
    """
    cache_key = f"run_metrics_{run_id}"
    try:
        harness = EvaluationHarness(db_path=_DEFAULT_DB_PATH)
        res = harness.evaluate_existing_run(run_id)
        if res is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Run '{run_id}' not found",
            )
        response_cache.set(cache_key, res)
        return res
    except HTTPException:
        raise
    except Exception as e:
        logger.warning(f"Metrics evaluation failed for {run_id}: {e}. Checking cache.")
        cached = response_cache.get(cache_key)
        if cached is not None:
            return RunMetricsResponse(**cached)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Metrics temporarily unavailable and no cached evaluation exists.",
        )


@app.get(
    "/api/cases/{transaction_id}",
    response_model=CaseDetailResponse,
    summary="Get case investigation details for a transaction",
)
async def get_case_detail(transaction_id: str):
    """
    Retrieve full case details for a transaction:
      - Raw transaction record
      - Exactly the 6 pipeline features
      - gbt_score, anomaly_score, final_score, decision
      - top_contributing_features derived from the GBT model's tree attribution for this specific sample
    Returns 404 if transaction_id does not exist.
    Falls back to cached last-known-good response if SQLite is locked/corrupted.
    """
    cache_key = f"case_detail_{transaction_id}"
    try:
        conn = get_resilient_db_connection()
        try:
            txn_row = conn.execute(
                "SELECT * FROM transactions WHERE id = ?",
                (transaction_id,),
            ).fetchone()
            if txn_row is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Transaction '{transaction_id}' not found",
                )

            txn = dict(txn_row)

            # Load MCC map and prior history for cardholder
            mcc_map = load_merchant_mcc_map(conn)
            history_rows = conn.execute(
                "SELECT * FROM transactions WHERE user_id = ? AND timestamp < ? ORDER BY timestamp ASC",
                (txn["user_id"], txn["timestamp"]),
            ).fetchall()
            history = [dict(h) for h in history_rows]

            # Compute exactly the 6 features
            feats = compute_features(txn, history, mcc_map)

            # Check if already scored in detection_results
            det_row = conn.execute(
                """
                SELECT d.gbt_score, d.anomaly_score, d.final_score, d.decision
                FROM detection_results d
                JOIN attack_attempts a ON d.attempt_id = a.id
                WHERE a.transaction_id = ?
                """,
                (transaction_id,),
            ).fetchone()

            if det_row:
                gbt_score = float(det_row["gbt_score"])
                anomaly_score = float(det_row["anomaly_score"])
                final_score = float(det_row["final_score"])
                decision = det_row["decision"]
            else:
                scored = score_transaction_object(txn, history, mcc_map)
                gbt_score = scored["gbt_score"]
                anomaly_score = scored["anomaly_score"]
                final_score = scored["final_score"]
                decision = scored["decision"]

            # Compute dynamic tree-path feature attribution
            X = np.array([[feats[name] for name in FEATURE_NAMES]], dtype=np.float32)
            top_contributions = explain_gbt_prediction(X)

            resp_obj = CaseDetailResponse(
                transaction=TransactionDetail(
                    id=txn["id"],
                    user_id=txn["user_id"],
                    merchant_id=txn["merchant_id"],
                    device_id=txn["device_id"],
                    amount=round(float(txn["amount"]), 2),
                    timestamp=txn["timestamp"],
                    is_legitimate=txn["is_legitimate"],
                    attack_family=txn["attack_family"],
                ),
                features=FeatureMap(
                    amount_vs_median_ratio=round(float(feats["amount_vs_median_ratio"]), 4),
                    time_delta_vs_median_cadence=round(float(feats["time_delta_vs_median_cadence"]), 4),
                    mcc_match_top5=int(feats["mcc_match_top5"]),
                    device_seen_before=int(feats["device_seen_before"]),
                    rolling_24h_count=int(feats["rolling_24h_count"]),
                    rolling_24h_amount=round(float(feats["rolling_24h_amount"]), 2),
                ),
                gbt_score=round(gbt_score, 4),
                anomaly_score=round(anomaly_score, 4),
                final_score=round(final_score, 4),
                decision=decision,
                top_contributing_features=[
                    FeatureContribution(
                        feature=c["feature"],
                        value=c["value"],
                        contribution=c["contribution"],
                        relative_importance=c["relative_importance"],
                    )
                    for c in top_contributions
                ],
            )
            response_cache.set(cache_key, resp_obj.model_dump())
            return resp_obj
        finally:
            conn.close()
    except HTTPException:
        raise
    except Exception as e:
        logger.warning(f"Case lookup failed for {transaction_id}: {e}. Serving cached response.")
        cached = response_cache.get(cache_key)
        if cached is not None:
            return CaseDetailResponse(**cached)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Case data temporarily unavailable and no cached state exists.",
        )

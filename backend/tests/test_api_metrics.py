"""
Unit and integration tests for GET /api/runs/{run_id}/metrics (T15).
"""

import sqlite3
import pytest
from starlette.testclient import TestClient

from backend.app.main import app
from backend.app.orchestrator import SimulationOrchestrator
from backend.app.harness import EvaluationHarness

client = TestClient(app)


def test_get_metrics_unknown_run_returns_404():
    """Unknown run_id returns HTTP 404."""
    response = client.get("/api/runs/non_existent_run_999/metrics")
    assert response.status_code == 404
    assert "not found" in response.json()["detail"].lower()


def test_get_metrics_unevaluated_run_returns_distinguished_state():
    """
    Run exists in DB with status='queued' or 'running', but is not completed.
    Returns HTTP 200 with evaluated=False, clearly distinguishing from 404.
    """
    conn = sqlite3.connect("data/aegis.db")
    run_id = "test_running_run_metrics_check"
    conn.execute(
        """
        INSERT OR REPLACE INTO runs (run_id, mode, attack_family, num_rounds, seed, status, current_round)
        VALUES (?, 'demo', 'baseline', 10, 42, 'running', 2)
        """,
        (run_id,),
    )
    conn.commit()
    conn.close()

    response = client.get(f"/api/runs/{run_id}/metrics")
    assert response.status_code == 200
    data = response.json()
    assert data["run_id"] == run_id
    assert data["status"] == "running"
    assert data["evaluated"] is False
    assert "not yet evaluated" in data["detail"].lower()


def test_get_metrics_completed_run_matches_t12_harness_exactly():
    """
    Execute a simulation run, evaluate via T12 harness, and confirm that
    GET /api/runs/{run_id}/metrics returns numbers that match T12 harness output exactly.
    """
    # 1. Run a 10-round simulation
    orchestrator = SimulationOrchestrator()
    run_res = orchestrator.run_simulation(
        mode="experiment",
        attack_family="baseline",
        num_rounds=10,
        seed=42,
    )
    run_id = run_res["run_id"]

    # 2. Get direct T12 harness output
    harness = EvaluationHarness()
    harness_output = harness.evaluate_existing_run(run_id=run_id, num_held_out_samples=50, seed=42)
    assert harness_output is not None

    # 3. Call API endpoint
    response = client.get(f"/api/runs/{run_id}/metrics")
    assert response.status_code == 200
    api_data = response.json()

    # 4. Verify exact match with harness output (no second calculation path)
    assert api_data["run_id"] == run_id
    assert api_data["status"] == "completed"
    assert api_data["evaluated"] is True
    assert api_data["adaptation_gain"] == pytest.approx(harness_output["adaptation_gain"], abs=1e-4)
    assert api_data["formula"] == harness_output["formula"]
    assert api_data["f1_adaptive_held_out"] == pytest.approx(harness_output["f1_adaptive_held_out"], abs=1e-4)
    assert api_data["f1_baseline_held_out"] == pytest.approx(harness_output["f1_baseline_held_out"], abs=1e-4)

    # 5. Verify 5-row table
    assert len(api_data["table_rows"]) == 5
    for api_row, harness_row in zip(api_data["table_rows"], harness_output["table_rows"]):
        assert api_row["defense"] == harness_row["defense"]
        assert api_row["condition"] == harness_row["condition"]
        assert api_row["precision"] == pytest.approx(harness_row["precision"], abs=1e-4)
        assert api_row["recall"] == pytest.approx(harness_row["recall"], abs=1e-4)
        assert api_row["f1"] == pytest.approx(harness_row["f1"], abs=1e-4)
        assert api_row["fpr"] == pytest.approx(harness_row["fpr"], abs=1e-4)

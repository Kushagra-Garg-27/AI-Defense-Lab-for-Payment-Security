"""
Unit and integration tests for FastAPI runs endpoints (T13).
"""

import pytest
from starlette.testclient import TestClient

from backend.app.main import app

client = TestClient(app)


def test_post_runs_valid_creates_201():
    """Valid POST /api/runs returns 201 with real run_id and status='queued'."""
    # Test baseline attack family
    payload1 = {
        "mode": "experiment",
        "attack_family": "baseline",
        "num_rounds": 5,
        "seed": 42,
    }
    response1 = client.post("/api/runs", json=payload1)
    assert response1.status_code == 201
    data1 = response1.json()
    assert "run_id" in data1
    assert data1["run_id"].startswith("run_")
    assert data1["status"] == "queued"

    # Test held_out attack family
    payload2 = {
        "mode": "demo",
        "attack_family": "held_out",
        "num_rounds": 5,
        "seed": 42,
    }
    response2 = client.post("/api/runs", json=payload2)
    assert response2.status_code == 201


def test_post_runs_invalid_payload_returns_400():
    """Missing or invalid fields in request body must return HTTP 400."""
    # 1. Missing num_rounds
    res1 = client.post("/api/runs", json={"mode": "demo", "attack_family": "baseline", "seed": 42})
    assert res1.status_code == 400

    # 2. Invalid mode value
    res2 = client.post(
        "/api/runs",
        json={"mode": "invalid_mode", "attack_family": "baseline", "num_rounds": 10, "seed": 42},
    )
    assert res2.status_code == 400

    # 3. Invalid attack_family value (e.g. 'adaptive' or 'unknown')
    res3_a = client.post(
        "/api/runs",
        json={"mode": "experiment", "attack_family": "adaptive", "num_rounds": 5, "seed": 42},
    )
    assert res3_a.status_code == 400

    # 4. Invalid num_rounds (<= 0)
    res3 = client.post(
        "/api/runs",
        json={"mode": "demo", "attack_family": "baseline", "num_rounds": -5, "seed": 42},
    )
    assert res3.status_code == 400

    # 5. Malformed non-JSON body
    res4 = client.post(
        "/api/runs",
        content="not a json",
        headers={"Content-Type": "application/json"},
    )
    assert res4.status_code == 400


def test_get_run_success_and_404():
    """GET /api/runs/{run_id} returns 200 with schema, unknown ID returns 404."""
    # 1. Create a run
    post_res = client.post(
        "/api/runs",
        json={"mode": "demo", "attack_family": "baseline", "num_rounds": 10, "seed": 99},
    )
    assert post_res.status_code == 201
    run_id = post_res.json()["run_id"]

    # 2. Query the run
    get_res = client.get(f"/api/runs/{run_id}")
    assert get_res.status_code == 200
    run_data = get_res.json()
    assert run_data["run_id"] == run_id
    assert run_data["status"] in ("queued", "running", "completed")
    assert isinstance(run_data["current_round"], int)
    assert run_data["total_rounds"] == 10

    # 3. Query non-existent run ID
    res_404 = client.get("/api/runs/non_existent_run_id_xyz")
    assert res_404.status_code == 404


def test_openapi_schema_matches_field_names():
    """Verify OpenAPI schema exposed at /openapi.json contains exact expected fields."""
    response = client.get("/openapi.json")
    assert response.status_code == 200
    schema = response.json()

    # Verify CreateRunRequest schema
    schemas = schema["components"]["schemas"]
    assert "CreateRunRequest" in schemas
    req_props = schemas["CreateRunRequest"]["properties"]
    assert "mode" in req_props
    assert "attack_family" in req_props
    assert "num_rounds" in req_props
    assert "seed" in req_props

    # Verify CreateRunResponse schema
    assert "CreateRunResponse" in schemas
    res_props = schemas["CreateRunResponse"]["properties"]
    assert "run_id" in res_props
    assert "status" in res_props

    # Verify GetRunResponse schema
    assert "GetRunResponse" in schemas
    get_props = schemas["GetRunResponse"]["properties"]
    assert "run_id" in get_props
    assert "status" in get_props
    assert "current_round" in get_props
    assert "total_rounds" in get_props

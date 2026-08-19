"""
Unit and integration tests for GET /api/runs/{run_id}/events (T14).
"""

import sqlite3
import pytest
from starlette.testclient import TestClient

from backend.app.main import app
from backend.app.orchestrator import SimulationOrchestrator

client = TestClient(app)


def test_get_events_unknown_run_returns_404():
    """Unknown run_id returns HTTP 404."""
    response = client.get("/api/runs/non_existent_run_123/events")
    assert response.status_code == 404
    assert "not found" in response.json()["detail"].lower()


def test_get_events_empty_run_returns_empty_array():
    """Polling before any events exist returns empty array and initial cursor, not an error."""
    # Create an empty run manually in SQLite
    conn = sqlite3.connect("data/aegis.db")
    run_id = "test_empty_run_abc"
    conn.execute(
        """
        INSERT OR REPLACE INTO runs (run_id, mode, attack_family, num_rounds, seed, status, current_round)
        VALUES (?, 'demo', 'baseline', 10, 42, 'queued', 0)
        """,
        (run_id,),
    )
    conn.commit()
    conn.close()

    response = client.get(f"/api/runs/{run_id}/events?since=0")
    assert response.status_code == 200
    data = response.json()
    assert data["events"] == []
    assert data["next_cursor"] == "0"


def test_cursor_polling_no_duplicates_no_skips():
    """
    Execute a 10-round simulation run and verify that repeated polling with
    since=next_cursor returns every single event exactly once (zero duplicates, zero skips).
    """
    # 1. Run a 10-round simulation
    orchestrator = SimulationOrchestrator()
    run_res = orchestrator.run_simulation(
        mode="experiment",
        attack_family="baseline",
        num_rounds=10,
        seed=123,
    )
    run_id = run_res["run_id"]

    # Verify database has 10 attack attempts
    conn = sqlite3.connect("data/aegis.db")
    total_attempts = conn.execute(
        "SELECT COUNT(*) FROM attack_attempts WHERE run_id = ?",
        (run_id,),
    ).fetchone()[0]
    conn.close()
    assert total_attempts == 10

    # 2. Simulate incremental polling
    polled_events = []
    seen_attempt_ids = set()
    cursor = "0"

    # Poll multiple times (e.g. 1st batch from 0, then from next_cursor)
    # 1st call from 0: gets all 10 events
    res1 = client.get(f"/api/runs/{run_id}/events?since={cursor}")
    assert res1.status_code == 200
    data1 = res1.json()
    batch1 = data1["events"]
    assert len(batch1) == 10
    assert data1["next_cursor"] == "10"

    for ev in batch1:
        assert ev["attempt_id"] not in seen_attempt_ids, "Duplicate event detected!"
        seen_attempt_ids.add(ev["attempt_id"])
        polled_events.append(ev)

    # 2nd call using next_cursor: should return 0 new events since run is at round 10
    cursor = data1["next_cursor"]
    res2 = client.get(f"/api/runs/{run_id}/events?since={cursor}")
    assert res2.status_code == 200
    data2 = res2.json()
    assert len(data2["events"]) == 0
    assert data2["next_cursor"] == "10"

    # 3. Simulate step-by-step cursor polling (since=0, since=3, since=7, etc.)
    res_partial_1 = client.get(f"/api/runs/{run_id}/events?since=0")
    events_p1 = res_partial_1.json()["events"]
    # rounds 1..10
    assert [e["round"] for e in events_p1] == list(range(1, 11))

    res_partial_2 = client.get(f"/api/runs/{run_id}/events?since=5")
    events_p2 = res_partial_2.json()["events"]
    # rounds 6..10
    assert [e["round"] for e in events_p2] == list(range(6, 11))
    assert res_partial_2.json()["next_cursor"] == "10"

    # 4. Verify DefenseUpdate attached on round 5 and 10
    ev_r5 = next(e for e in events_p1 if e["round"] == 5)
    assert ev_r5["defense_update"] is not None
    assert "v_run_" in ev_r5["defense_update"]["model_version"]
    assert isinstance(ev_r5["defense_update"]["f1"], float)

    ev_r4 = next(e for e in events_p1 if e["round"] == 4)
    assert ev_r4["defense_update"] is None

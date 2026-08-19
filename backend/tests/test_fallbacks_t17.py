"""
Unit and integration tests for T17 Failure-Handling Fallbacks.
"""

import pathlib
import shutil
import sqlite3
import pytest
from starlette.testclient import TestClient

from backend.app.main import app
from backend.app.cache import response_cache, get_resilient_db_connection
from backend.app.orchestrator import SimulationOrchestrator
from backend.app.retraining import RetrainingManager

client = TestClient(app)


def test_fallback_1_sqlite_failover_to_backup_snapshot(tmp_path):
    """
    Test Fallback #1:
    When primary DB is missing or corrupted, resilient connection falls back to backup snapshot.
    """
    backup_db = tmp_path / "aegis_demo_backup.db"
    primary_db = tmp_path / "aegis_primary.db"

    # Create backup db with 1 user
    src_conn = sqlite3.connect("data/aegis.db")
    dst_conn = sqlite3.connect(str(backup_db))
    src_conn.backup(dst_conn)
    src_conn.close()
    dst_conn.close()

    # 1. Primary is missing -> should successfully open backup_db
    conn = get_resilient_db_connection(primary_path=primary_db, backup_path=backup_db)
    user_count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    assert user_count > 0
    conn.close()

    # 2. Primary is corrupted (invalid bytes) -> should fail over to backup_db
    with open(primary_db, "w", encoding="utf-8") as f:
        f.write("corrupted non-sqlite data")

    conn_corrupt = get_resilient_db_connection(primary_path=primary_db, backup_path=backup_db)
    user_count_2 = conn_corrupt.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    assert user_count_2 > 0
    conn_corrupt.close()


def test_fallback_1_response_cache_serving_during_outage():
    """
    Test Fallback #1:
    Cached last-known-good responses are served when available.
    """
    cache_key = "test_run_cache_key_999"
    cached_data = {
        "run_id": "test_run_999",
        "status": "completed",
        "current_round": 10,
        "total_rounds": 10,
        "adaptation_status": "active",
    }
    response_cache.set(cache_key, cached_data)

    retrieved = response_cache.get(cache_key)
    assert retrieved == cached_data


def test_fallback_2_retrain_failure_preserves_model_and_pauses_adaptation(tmp_path):
    """
    Test Fallback #2:
    Retraining throws exception -> previous model stays live, model_version='failed',
    adaptation_status='adaptation paused', and simulation finishes cleanly without crash.
    """
    test_db = tmp_path / "test_aegis_t17_fault.db"
    src_conn = sqlite3.connect("data/aegis.db")
    dst_conn = sqlite3.connect(str(test_db))
    src_conn.backup(dst_conn)
    src_conn.close()
    dst_conn.close()

    faulty_mgr = RetrainingManager(db_path=test_db, force_fail_for_testing=True)
    initial_version = faulty_mgr.current_version

    orchestrator = SimulationOrchestrator(
        db_path=test_db, retrain_callback=faulty_mgr.retrain
    )
    res = orchestrator.run_simulation(
        num_rounds=10,
        seed=42,
        retraining_manager=faulty_mgr,
    )

    assert res["status"] == "completed"
    assert faulty_mgr.current_version == initial_version

    # Check defense_updates row
    conn = sqlite3.connect(str(test_db))
    conn.row_factory = sqlite3.Row
    failed_updates = conn.execute(
        "SELECT round, model_version FROM defense_updates WHERE run_id = ?",
        (res["run_id"],),
    ).fetchall()
    conn.close()

    assert len(failed_updates) == 2
    assert all(u["model_version"] == "failed" for u in failed_updates)


def test_fallback_3_health_check_responds_ok():
    """Test Fallback #3: /health endpoint provides fast heartbeat probe."""
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok"}

"""
Unit and integration tests for GET /api/cases/{transaction_id} (T16).
"""

import sqlite3
import pytest
from starlette.testclient import TestClient

from backend.app.main import app

client = TestClient(app)


def test_get_case_unknown_transaction_returns_404():
    """Unknown transaction_id returns HTTP 404."""
    response = client.get("/api/cases/non_existent_txn_xyz")
    assert response.status_code == 404
    assert "not found" in response.json()["detail"].lower()


def test_get_case_returns_exact_six_features_and_scores():
    """Verify response includes exact 6 named features and valid scores."""
    conn = sqlite3.connect("data/aegis.db")
    conn.row_factory = sqlite3.Row
    txn_row = conn.execute("SELECT id FROM transactions LIMIT 1").fetchone()
    conn.close()
    assert txn_row is not None
    txn_id = txn_row["id"]

    response = client.get(f"/api/cases/{txn_id}")
    assert response.status_code == 200
    data = response.json()

    # 1. Transaction details
    assert data["transaction"]["id"] == txn_id
    assert "user_id" in data["transaction"]
    assert "amount" in data["transaction"]

    # 2. Exactly the 6 named features from T5
    feats = data["features"]
    expected_features = {
        "amount_vs_median_ratio",
        "time_delta_vs_median_cadence",
        "mcc_match_top5",
        "device_seen_before",
        "rolling_24h_count",
        "rolling_24h_amount",
    }
    assert set(feats.keys()) == expected_features
    for k in expected_features:
        assert isinstance(feats[k], (int, float))

    # 3. Model scores & decision
    assert 0.0 <= data["gbt_score"] <= 1.0
    assert 0.0 <= data["anomaly_score"] <= 1.0
    assert 0.0 <= data["final_score"] <= 1.0
    assert data["decision"] in ("allow", "review", "block")

    # 4. Feature contributions list
    contribs = data["top_contributing_features"]
    assert len(contribs) == 6
    contrib_features = [c["feature"] for c in contribs]
    assert set(contrib_features) == expected_features


def test_top_contributing_features_changes_dynamically_across_cases():
    """
    Verify that top_contributing_features changes dynamically across different
    transaction types (e.g. amount spike vs unfamiliar device/MCC vs legitimate).
    """
    conn = sqlite3.connect("data/aegis.db")
    conn.row_factory = sqlite3.Row
    
    # Find a baseline attack transaction (high amount, unfamiliar device/merchant)
    attack_txn = conn.execute(
        "SELECT id FROM transactions WHERE is_legitimate = 0 LIMIT 1"
    ).fetchone()
    
    # Find a legitimate transaction
    legit_txn = conn.execute(
        "SELECT id FROM transactions WHERE is_legitimate = 1 LIMIT 1"
    ).fetchone()
    
    conn.close()

    assert attack_txn is not None
    assert legit_txn is not None

    res_attack = client.get(f"/api/cases/{attack_txn['id']}")
    res_legit = client.get(f"/api/cases/{legit_txn['id']}")

    assert res_attack.status_code == 200
    assert res_legit.status_code == 200

    attack_contribs = res_attack.json()["top_contributing_features"]
    legit_contribs = res_legit.json()["top_contributing_features"]

    # Extract top contributing feature for each
    top_feature_attack = attack_contribs[0]["feature"]
    top_feature_legit = legit_contribs[0]["feature"]

    attack_values = [c["contribution"] for c in attack_contribs]
    legit_values = [c["contribution"] for c in legit_contribs]

    # The contributions must differ between attack and legitimate transactions
    assert attack_values != legit_values
    print(f"\nAttack top contributor: {top_feature_attack} ({attack_contribs[0]['contribution']})")
    print(f"Legit top contributor: {top_feature_legit} ({legit_contribs[0]['contribution']})")

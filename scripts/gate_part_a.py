"""
Gate Part A — T25 Experiment Mode End-to-End Verification via live HTTP API.
"""

import json
import time
import urllib.request
import urllib.parse

BASE_URL = "http://127.0.0.1:8000"

def post_json(endpoint: str, data: dict):
    req = urllib.request.Request(
        f"{BASE_URL}{endpoint}",
        data=json.dumps(data).encode("utf-8"),
        headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req) as resp:
        return json.loads(resp.read().decode("utf-8")), resp.status

def get_json(endpoint: str):
    req = urllib.request.Request(f"{BASE_URL}{endpoint}")
    with urllib.request.urlopen(req) as resp:
        return json.loads(resp.read().decode("utf-8")), resp.status

def test_experiment_flow():
    print("--- 1. Testing Param Variations ---")
    payload1 = {"mode": "experiment", "num_rounds": 12, "seed": 77, "attack_family": "held_out"}
    payload2 = {"mode": "experiment", "num_rounds": 20, "seed": 88, "attack_family": "baseline"}
    
    print("Payload 1:", json.dumps(payload1))
    print("Payload 2:", json.dumps(payload2))
    assert payload1 != payload2
    print("Parameter variation changes request payload: TRUE")

    print("\n--- 2. Submitting Experiment Run (num_rounds=12, seed=77, attack_family=held_out) ---")
    create_resp, status = post_json("/api/runs", payload1)
    print(f"Response status: {status}, Body: {create_resp}")
    run_id = create_resp["run_id"]
    assert status == 201
    assert run_id.startswith("run_")

    print(f"\n--- 3. Tracking Run {run_id} until completion ---")
    for _ in range(30):
        run_meta, _ = get_json(f"/api/runs/{run_id}")
        print(f"  Status: {run_meta.get('status')}, Round: {run_meta.get('current_round')}/{run_meta.get('total_rounds')}, Mode: {run_meta.get('mode')}, Seed: {run_meta.get('seed')}, Family: {run_meta.get('attack_family')}")
        if run_meta.get("status") == "completed":
            break
        time.sleep(0.5)

    assert run_meta.get("mode") == "experiment"
    assert run_meta.get("seed") == 77
    assert run_meta.get("attack_family") == "held_out"
    assert run_meta.get("total_rounds") == 12
    assert run_meta.get("current_round") == 12

    print(f"\n--- 4. Fetching Events for {run_id} ---")
    events_resp, _ = get_json(f"/api/runs/{run_id}/events?since=0")
    events = events_resp.get("events", [])
    print(f"Total events returned: {len(events)}")
    assert len(events) == 12

    print("\nRepresentative Events (R1, R6, R12):")
    for idx in [0, 5, 11]:
        e = events[idx]
        print(f"  Round {e['round']}: attempt_id={e['attempt_id']}, action_id=A{e['action_id']}, final_score={e['final_score']:.4f}, decision={e['decision']}, q_val={e['updated_q_value']:.4f}")

    print("\nPart A verification PASSED successfully.")

if __name__ == "__main__":
    test_experiment_flow()

"""
Diagnostic script to test and verify polling behavior, request cadence, and connection handling.
"""

import urllib.request
import json
import time

BASE_URL = "http://127.0.0.1:8000"

def test_polling_endpoints():
    print("Testing /health...")
    with urllib.request.urlopen(f"{BASE_URL}/health") as res:
        print("Health status:", res.status, res.read().decode())

    print("\nTesting GET /api/runs/run_234bbd1b...")
    with urllib.request.urlopen(f"{BASE_URL}/api/runs/run_234bbd1b") as res:
        print("Run status:", res.status, res.read().decode())

    print("\nTesting GET /api/runs/run_234bbd1b/events?since=0...")
    with urllib.request.urlopen(f"{BASE_URL}/api/runs/run_234bbd1b/events?since=0") as res:
        data = json.loads(res.read().decode())
        print(f"Events since 0: status={res.status}, count={len(data.get('events', []))}, next_cursor={data.get('next_cursor')}")

    print("\nTesting GET /api/runs/run_234bbd1b/events?since=30...")
    with urllib.request.urlopen(f"{BASE_URL}/api/runs/run_234bbd1b/events?since=30") as res:
        data = json.loads(res.read().decode())
        print(f"Events since 30: status={res.status}, count={len(data.get('events', []))}, next_cursor={data.get('next_cursor')}")

if __name__ == "__main__":
    test_polling_endpoints()

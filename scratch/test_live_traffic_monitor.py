"""
Live traffic monitor and control test script.
Simulates client traffic and verifies server responses, request cadence, and socket connection stability.
"""

import time
import json
import urllib.request
import urllib.error

BASE_URL = "http://127.0.0.1:8000"

def test_single_poller_cadence():
    print("=" * 70)
    print("TEST 1: SINGLE POLLER CADENCE (10 seconds, since=0 -> since=30)")
    print("=" * 70)
    
    start_time = time.time()
    request_count = 0
    cursor = "0"
    
    while time.time() - start_time < 10.0:
        req_start = time.time()
        url = f"{BASE_URL}/api/runs/run_234bbd1b/events?since={cursor}"
        try:
            with urllib.request.urlopen(url) as res:
                data = json.loads(res.read().decode())
                cursor = data.get("next_cursor", cursor)
                status_code = res.status
        except urllib.error.HTTPError as e:
            status_code = e.code
            
        req_end = time.time()
        request_count += 1
        print(f"[{time.strftime('%H:%M:%S')}] GET /events?since={cursor} -> {status_code} (took {(req_end - req_start)*1000:.1f}ms)")
        time.sleep(0.5)
        
    print(f"Total requests in 10s: {request_count} (Expected ~18-20 with 500ms intervals)")

def test_long_running_stability():
    print("\n" + "=" * 70)
    print("TEST 2: 30-SECOND EXTENDED STABILITY TEST (Cadence & Socket Check)")
    print("=" * 70)
    
    start_time = time.time()
    req_count = 0
    errors = 0
    
    while time.time() - start_time < 30.0:
        try:
            with urllib.request.urlopen(f"{BASE_URL}/api/runs/run_234bbd1b/events?since=30") as res:
                if res.status != 200:
                    errors += 1
        except Exception as e:
            errors += 1
            print(f"Error: {e}")
        req_count += 1
        time.sleep(0.5)
        
    print(f"Completed {req_count} requests in 30s with {errors} errors (Error rate: {errors/req_count*100:.1f}%)")

if __name__ == "__main__":
    test_single_poller_cadence()
    test_long_running_stability()

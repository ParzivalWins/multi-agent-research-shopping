import requests
import json
import os

# Configuration from dispatcher.py or current gcloud run list
SERVICES = {
    "dispatcher": "https://dispatcher-372758856412.us-central1.run.app",
    "researcher": "https://researcher-372758856412.us-central1.run.app",
    "shopper": "https://shopper-372758856412.us-central1.run.app",
    "visual-researcher": "https://visual-researcher-372758856412.us-central1.run.app"
}

def test_reachability():
    print(f"\n--- Multi-Agent Integration Heartbeat Test ---\n")
    
    for name, url in SERVICES.items():
        print(f"Testing {name.upper()} at {url}...")
        try:
            # We use a GET to the root or a dummy POST to see if the server responds
            # ADK and FastAPI both respond to /health or root
            resp = requests.get(url, timeout=5)
            status = resp.status_code
            print(f"  Result: {status} ({'OK' if status < 400 else 'Error/Redirect'})")
        except Exception as e:
            print(f"  Result: FAILED to reach service - {e}")

    print(f"\n--- Individual Endpoint Tests ---\n")
    
    # Test Researcher /run endpoint (DUMMY payload)
    researcher_run = f"{SERVICES['researcher']}/run"
    print(f"Testing Researcher /run endpoint...")
    try:
        # Pinging /run without auth might fail, but we check the code
        resp = requests.post(researcher_run, json={"query": "test"}, timeout=5)
        print(f"  Result: {resp.status_code} - Body Sample: {resp.text[:50]}")
    except Exception as e:
        print(f"  Result: FAILED - {e}")

if __name__ == "__main__":
    test_reachability()

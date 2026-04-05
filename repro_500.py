import requests
import subprocess
import time
import os

def run_repro():
    # 1. Start the ADK server in the background
    # We use -u to make sure output is not buffered
    server_process = subprocess.Popen(
        ["python", "-m", "google.adk.cli.adk_api_server", "--port", "8033", "--agents-dir", "."],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
        universal_newlines=True
    )
    
    print("Waiting for server to start...")
    time.sleep(3)  # Give it some time to bind
    
    # 2. Check if server is running
    try:
        response = requests.get("http://localhost:8033/dev-ui/config")
        print(f"Health check: {response.status_code}")
    except Exception as e:
        print(f"Health check failed: {e}")
        server_process.terminate()
        return

    # 3. Simulate the Dispatcher's /run request
    # Note: Using camelCase as dispatcher does
    payload = {
        "appName": "researcher_agent",
        "userId": "test-user",
        "sessionId": "test-session",
        "newMessage": {"role": "user", "parts": [{"text": "TEST"}]},
    }
    
    print(f"Sending request: {payload}")
    try:
        response = requests.post("http://localhost:8033/run", json=payload)
        print(f"Response status: {response.status_code}")
        print(f"Response body: {response.text}")
    except Exception as e:
        print(f"Request failed: {e}")

    # 4. Stop the server and print logs
    print("\n--- Server Logs ---")
    server_process.terminate()
    try:
        outs, errs = server_process.communicate(timeout=5)
        print(outs)
    except Exception as e:
        print(f"Could not get logs: {e}")

if __name__ == "__main__":
    run_repro()

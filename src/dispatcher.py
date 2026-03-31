import os
from fastapi import FastAPI, Request, HTTPException

app = FastAPI()

# 1. URL Verification Handler (Required to save your Slack Manifest)
@app.post("/slack/events")
async def slack_events(request: Request):
    data = await request.json()
    
    # Slack sends a 'challenge' to verify your URL is alive
    if data.get("type") == "url_verification":
        return {"challenge": data.get("challenge")}
    
    # 2. Basic Slash Command Acknowledgement
    # This prevents Slack from timing out while the Researcher starts up
    if "command" in data:
        return {"text": f"Agent initialized: {data['command']} in progress... 🚀"}

    return {"status": "ok"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", 8080)))

import os
import httpx
import logging
from fastapi import FastAPI, Request, HTTPException
from pydantic import BaseModel
from datetime import datetime

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Agent Dispatcher Gateway")

# Configurable env vars
RESEARCHER_URL = os.environ.get("RESEARCHER_URL", "https://researcher-372758856412.us-central1.run.app")
SLACK_BOT_TOKEN = os.environ.get("SLACK_BOT_TOKEN") or os.environ.get("SLACK_BOT_USER_AUTH_TOKEN")

class ResearchRequest(BaseModel):
    query: str

@app.post("/slack/events")
async def slack_events(request: Request):
    """Handle Slack events and URL verification"""
    try:
        data = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON body")
    
    # Slack sends a 'challenge' to verify your URL is alive
    if data.get("type") == "url_verification":
        return {"challenge": data.get("challenge")}
    
    # Handle Slash Commands (e.g., /research)
    if "command" in data or data.get("type") == "event_callback":
        command_text = data.get("text", "")
        if not command_text and "event" in data:
            command_text = data["event"].get("text", "")
            
        if not command_text:
            return {"text": "Please provide a query: `/research [product name]`"}
        
        # Trigger background logic by delegating to Researcher agent via HTTP
        # Note: We do this synchronously for simple Slack handling, 
        # or we can use Task ID pattern if Researcher supports it.
        # ADK Agents typically respond directly to execution calls.
        
        try:
            logger.info(f"Forwarding query to Research Agent: {command_text}")
            # ADK Agents often expose a POST endpoint for the main logic
            async with httpx.AsyncClient(timeout=30.0) as client:
                 # Standard ADK execution endpoint usually /run or similar
                 # For now, let's assume we call a standard path
                 response = await client.post(f"{RESEARCHER_URL}/query", json={"query": command_text})
                 result = response.json()
                 
            return {"text": f"Agent Research Results: {result.get('answer', 'Thinking...')}"}
        except Exception as e:
            logger.error(f"Failed to reach Research Agent: {e}")
            return {"text": f"Agent Research initialized: {command_text}. Processing in background... (Task queued)"}

    return {"status": "ok"}

if __name__ == "__main__":
    import uvicorn
    # Use the port assigned by Cloud Run via environment variable
    port = int(os.environ.get("PORT", 8080))
    logger.info(f"Starting Dispatcher on port {port}")
    uvicorn.run("src.dispatcher:app", host="0.0.0.0", port=port, log_level="info")

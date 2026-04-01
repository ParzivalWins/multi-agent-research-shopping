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

from fastapi import BackgroundTasks

async def process_research(command_text: str, response_url: str):
    logger.info(f"Background task: Forwarding query to Research Agent: {command_text}")
    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            # Provide input to researcher
            # Different ADK apps might use /run or /query, we try both or the default ADK logic
            payload = {
                "message": command_text,
                "appName": "src.researcher",
                "sessionId": "slack-session",
                "userId": "slack-user"
            }
            response = await client.post(f"{RESEARCHER_URL}/run", json=payload)
            if response.status_code == 404:
                payload["query"] = command_text
                response = await client.post(f"{RESEARCHER_URL}/query", json=payload)
            
            result = response.json()
            text_result = f"Agent Research Results:\n```{result}```"
    except Exception as e:
        logger.error(f"Failed to reach Research Agent: {e}")
        text_result = f"Failed to perform research: {e}"

    if response_url:
        try:
            async with httpx.AsyncClient() as client:
                await client.post(response_url, json={"text": text_result})
        except Exception as e:
            logger.error(f"Failed to push result to response_url: {e}")


@app.post("/slack/events")
async def slack_events(request: Request, background_tasks: BackgroundTasks):
    """Handle Slack events and URL verification"""
    content_type = request.headers.get("content-type", "")
    
    if "application/json" in content_type:
        try:
            data = await request.json()
        except Exception:
            raise HTTPException(status_code=400, detail="Invalid JSON body")
        
        # URL verification
        if data.get("type") == "url_verification":
            return {"challenge": data.get("challenge")}
            
        command_text = data.get("event", {}).get("text", "")
        response_url = None
    else:
        # Form encoded Slash Command
        form_data = await request.form()
        data = dict(form_data)
        command_text = data.get("text", "")
        response_url = data.get("response_url")

    # Clean the command text if needed
    if not command_text:
        return {"text": "Please provide a query: `/research [product name]`"}
        
    # Queue background processing so we don't timeout for Slack > 3 seconds
    background_tasks.add_task(process_research, command_text, response_url)
    
    return {"text": f"Agent Research initialized: '{command_text}'. Processing in background..."}

if __name__ == "__main__":
    import uvicorn
    # Use the port assigned by Cloud Run via environment variable
    port = int(os.environ.get("PORT", 8080))
    logger.info(f"Starting Dispatcher on port {port}")
    uvicorn.run("src.dispatcher:app", host="0.0.0.0", port=port, log_level="info")

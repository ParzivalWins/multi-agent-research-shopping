import os
import logging
from fastapi import FastAPI, Request, HTTPException
from pydantic import BaseModel
from datetime import datetime
from celery.result import AsyncResult
from src.researcher import celery_app, perform_research

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Agent Dispatcher Gateway")

# Simple in-memory storage for demo purposes (In production use Redis or DB)
db = {}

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
    if "command" in data:
        command_text = data.get("text", "")
        if not command_text:
            return {"text": "Please provide a query: `/research [product name]`"}
        
        # Trigger background task
        task = perform_research.delay(command_text)
        
        # Store initial record
        db[task.id] = {
            "query": command_text,
            "status": "pending",
            "created_at": datetime.now().isoformat()
        }
        
        return {"text": f"Agent initialized: {command_text} in progress (Task ID: {task.id})... 🚀"}

    return {"status": "ok"}

@app.get("/status/{task_id}")
async def get_status(task_id: str):
    """Check task status and return result if ready"""
    task_result = AsyncResult(task_id, app=celery_app)
    
    if task_result.failed():
        return {
            "task_id": task_id,
            "status": "failed",
            "error": str(task_result.result)
        }
    
    if task_result.ready():
        return {
            "task_id": task_id,
            "status": "completed",
            "result": task_result.result
        }
    
    return {
        "task_id": task_id,
        "status": task_result.state
    }

@app.get("/results/{task_id}")
async def get_results(task_id: str):
    """Retrieve search results from internal 'database'"""
    if task_id not in db:
        raise HTTPException(status_code=404, detail="Task not found")
    return db[task_id]

if __name__ == "__main__":
    import uvicorn
    # Use the port assigned by Cloud Run via environment variable
    port = int(os.environ.get("PORT", 8000))
    uvicorn.run(app, host="0.0.0.0", port=port)
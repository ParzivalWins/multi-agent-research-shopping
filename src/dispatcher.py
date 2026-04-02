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

SHOPPER_URL = os.environ.get("SHOPPER_URL", "https://shopper-372758856412.us-central1.run.app")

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
                "appName": "researcher_agent",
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



async def process_shopper_tracking(command_text: str, channel_id: str, response_url: str):
    logger.info(f"Background task: Starting Amazon Shopper Tracking for {command_text} in {channel_id}")
    try:
        # Clean up the URL format from Slack (sometimes it sends `<http://...|...>` or `<http://...>`)
        url = command_text.strip()
        if url.startswith("<") and url.endswith(">"):
            url = url[1:-1].split("|")[0]

        async with httpx.AsyncClient(timeout=30.0) as client:
            payload = {
                "message": f"Start tracking {url} for channel {channel_id}",
                "appName": "shopper_agent",
                "sessionId": f"slack-session-{channel_id}",
                "userId": "slack-user"
            }
            res = await client.post(f"{SHOPPER_URL}/run", json=payload)
            if res.status_code == 200:
                result_text = res.json()
            else:
                result_text = "Failed to get response from Shopper Agent."

        # Send a Block Kit message with the Stop Tracking button
        blocks = [
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": result_text
                }
            },
            {
                "type": "actions",
                "elements": [
                    {
                        "type": "button",
                        "text": {
                            "type": "plain_text",
                            "text": "Stop Tracking"
                        },
                        "style": "danger",
                        "value": url,
                        "action_id": "stop_tracking_action"
                    }
                ]
            }
        ]

        if response_url:
            async with httpx.AsyncClient() as client:
                await client.post(response_url, json={"blocks": blocks})

    except Exception as e:
        logger.error(f"Failed to start tracking: {e}")
        if response_url:
            async with httpx.AsyncClient() as client:
                await client.post(response_url, json={"text": f"Failed to start tracking: {e}"})

@app.post("/trigger/daily-shopper")
async def trigger_daily_shopper(background_tasks: BackgroundTasks):
    """
    Endpoint intended to be triggered daily via Google Cloud Scheduler.
    It kicks off the price checking routine in the background.
    """
    logger.info("Received daily shopper trigger")
    
    async def run_daily_checks():
        try:
            import json
            async with httpx.AsyncClient(timeout=120.0) as shopper_client:
                payload = {
                    "message": "Check prices",
                    "appName": "shopper_agent",
                    "sessionId": "system-daily-check",
                    "userId": "system"
                }
                res = await shopper_client.post(f"{SHOPPER_URL}/run", json=payload)
                # the tool returns a JSON string, which the agent should return
                try:
                    alerts = json.loads(res.json())
                except:
                    alerts = []
        except Exception as e:
            logger.error(f"Failed to communicate with Shopper Agent for daily checks: {e}")
            alerts = []
            
        for alert in alerts:
            channel = alert.get("channel")
            message = alert.get("message")
            if channel and message:
                try:
                    # Depending on how the Slack app is configured, we need to send
                    # the alert message to the specific channel using Slack's Web API
                    # Using token-based authentication since we don't have a response_url here.
                    if SLACK_BOT_TOKEN:
                        async with httpx.AsyncClient() as client:
                            headers = {
                                "Authorization": f"Bearer {SLACK_BOT_TOKEN}",
                                "Content-Type": "application/json"
                            }
                            # Include the Stop Tracking button on alerts too!
                            url = alert.get("url", "")
                            blocks = [
                                {
                                    "type": "section",
                                    "text": {
                                        "type": "mrkdwn",
                                        "text": message
                                    }
                                },
                                {
                                    "type": "actions",
                                    "elements": [
                                        {
                                            "type": "button",
                                            "text": {
                                                "type": "plain_text",
                                                "text": "Stop Tracking"
                                            },
                                            "style": "danger",
                                            "value": url,
                                            "action_id": "stop_tracking_action"
                                        }
                                    ]
                                }
                            ]

                            payload = {
                                "channel": channel,
                                "blocks": blocks
                            }
                            await client.post("https://slack.com/api/chat.postMessage", headers=headers, json=payload)
                    else:
                        logger.error("SLACK_BOT_TOKEN is not set. Cannot send daily alerts.")
                except Exception as e:
                    logger.error(f"Failed to send alert to {channel}: {e}")

    background_tasks.add_task(run_daily_checks)
    return {"status": "Daily check triggered"}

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

        # Handle Block Kit interactions (like our stop tracking button)
        import json
        if "payload" in data:
            payload = json.loads(data["payload"])
            if payload.get("type") == "block_actions":
                for action in payload.get("actions", []):
                    if action.get("action_id") == "stop_tracking_action":
                        url_to_stop = action.get("value")
                        async with httpx.AsyncClient(timeout=15.0) as shopper_client:
                            shopper_request = {
                                "message": f"Stop tracking {url_to_stop}",
                                "appName": "shopper_agent",
                                "sessionId": "slack-interaction",
                                "userId": "slack-user"
                            }
                            res = await shopper_client.post(f"{SHOPPER_URL}/run", json=shopper_request)
                            result_msg = res.json() if res.status_code == 200 else "Failed to stop tracking."

                        response_url = payload.get("response_url")
                        if response_url:
                            async with httpx.AsyncClient() as client:
                                await client.post(response_url, json={"text": result_msg, "replace_original": True})
                return {"status": "ok"}

        command_text = data.get("event", {}).get("text", "")
        command_name = ""
        response_url = None
        channel_id = data.get("event", {}).get("channel", "")
    else:
        # Form encoded Slash Command
        form_data = await request.form()
        data = dict(form_data)

        # Check if it's an interactive payload URL encoded
        import json
        if "payload" in data:
            payload = json.loads(data["payload"])
            if payload.get("type") == "block_actions":
                for action in payload.get("actions", []):
                    if action.get("action_id") == "stop_tracking_action":
                        url_to_stop = action.get("value")
                        async with httpx.AsyncClient(timeout=15.0) as shopper_client:
                            shopper_request = {
                                "message": f"Stop tracking {url_to_stop}",
                                "appName": "shopper_agent",
                                "sessionId": "slack-interaction",
                                "userId": "slack-user"
                            }
                            res = await shopper_client.post(f"{SHOPPER_URL}/run", json=shopper_request)
                            result_msg = res.json() if res.status_code == 200 else "Failed to stop tracking."

                        response_url = payload.get("response_url")
                        if response_url:
                            async with httpx.AsyncClient() as client:
                                await client.post(response_url, json={"text": result_msg, "replace_original": True})
                return {"status": "ok"}

        command_text = data.get("text", "")
        command_name = data.get("command", "")
        response_url = data.get("response_url")
        channel_id = data.get("channel_id", "")

    # Handle /Amazon-Shopper explicitly
    if command_name.lower() in ["/amazon-shopper"]:
        if not command_text:
             return {"text": "Please provide an Amazon product URL: `/Amazon-Shopper [url]`"}
        background_tasks.add_task(process_shopper_tracking, command_text, channel_id, response_url)
        return {"text": f"Initializing Amazon Shopper for '{command_text}'. Processing in background..."}

    # Default to researcher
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

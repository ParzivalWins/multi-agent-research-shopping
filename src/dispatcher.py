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
SHOPPER_URL = os.environ.get("SHOPPER_URL", "https://shopper-372758856412.us-central1.run.app")
VISUAL_RESEARCHER_URL = os.environ.get("VISUAL_RESEARCHER_URL", "https://visual-researcher-372758856412.us-central1.run.app")
SLACK_BOT_TOKEN = os.environ.get("SLACK_BOT_TOKEN") or os.environ.get("SLACK_BOT_USER_AUTH_TOKEN")

class ResearchRequest(BaseModel):
    query: str

from fastapi import BackgroundTasks


def _extract_text(adk_response) -> str:
    """Extract the agent's plain-text reply from an ADK /run response."""
    if isinstance(adk_response, str):
        return adk_response
    if isinstance(adk_response, list):
        parts = []
        for event in adk_response:
            if not isinstance(event, dict):
                continue
            content = event.get("content", {})
            if isinstance(content, dict):
                for p in content.get("parts", []):
                    if isinstance(p, dict) and p.get("text"):
                        parts.append(p["text"])
            elif isinstance(event.get("text"), str):
                parts.append(event["text"])
        return "\n".join(parts) if parts else str(adk_response)
    if isinstance(adk_response, dict):
        for key in ("output", "response", "text", "message"):
            if adk_response.get(key):
                return str(adk_response[key])
        content = adk_response.get("content", {})
        if isinstance(content, dict):
            for p in content.get("parts", []):
                if isinstance(p, dict) and p.get("text"):
                    return p["text"]
    return str(adk_response)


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
            text_result = f"*Research Results:*\n{_extract_text(result)}"
    except Exception as e:
        logger.error(f"Failed to reach Research Agent: {e}")
        text_result = f"Failed to perform research: {e}"

    if response_url:
        try:
            async with httpx.AsyncClient() as client:
                await client.post(response_url, json={"text": text_result})
        except Exception as e:
            logger.error(f"Failed to push result to response_url: {e}")



async def process_visual_research(command_text: str, response_url: str):
    logger.info(f"Background task: Forwarding query to Visual Research Agent: {command_text}")
    try:
        async with httpx.AsyncClient(timeout=90.0) as client:
            payload = {
                "message": command_text,
                "appName": "visual_researcher_agent",
                "sessionId": "slack-visual-session",
                "userId": "slack-user",
            }
            response = await client.post(f"{VISUAL_RESEARCHER_URL}/run", json=payload)
            result = response.json()
            text_result = f"*Visual Research Results:*\n{_extract_text(result)}"
    except Exception as e:
        logger.error(f"Failed to reach Visual Research Agent: {e}")
        text_result = f"Failed to perform visual research: {e}"

    if response_url:
        try:
            async with httpx.AsyncClient() as client:
                await client.post(response_url, json={"text": text_result})
        except Exception as e:
            logger.error(f"Failed to push visual result to response_url: {e}")


async def process_shopper_tracking(command_text: str, channel_id: str, response_url: str):
    logger.info(f"Background task: Starting Amazon Shopper Tracking for {command_text} in {channel_id}")
    try:
        # Clean up the URL format from Slack (sometimes it sends `<http://...|...>` or `<http://...>`)
        raw = command_text.strip()
        if raw.startswith("<") and raw.endswith(">"):
            raw = raw[1:-1].split("|")[0]

        # Path 1: direct Amazon URL
        # Path 2: product name → researcher finds the Amazon URL first
        if raw.lower().startswith("http"):
            url = raw
        else:
            # Research-assisted path: ask researcher to find the Amazon URL
            logger.info(f"Product name detected, consulting researcher for: {raw}")
            url = None
            try:
                async with httpx.AsyncClient(timeout=60.0) as research_client:
                    res_payload = {
                        "message": f"Find the Amazon product URL for: {raw}. Return just the URL.",
                        "appName": "researcher_agent",
                        "sessionId": f"shopper-research-{channel_id}",
                        "userId": "slack-user",
                    }
                    res = await research_client.post(f"{RESEARCHER_URL}/run", json=res_payload)
                    if res.status_code == 200:
                        research_text = _extract_text(res.json())
                        # Pull the first https://amazon.com or https://www.amazon.com URL found
                        import re
                        amazon_urls = re.findall(r'https?://(?:www\.)?amazon\.com/[^\s>"\']+', research_text)
                        if amazon_urls:
                            url = amazon_urls[0].rstrip(".,;)")
                            logger.info(f"Researcher found Amazon URL: {url}")
            except Exception as re:
                logger.error(f"Researcher lookup failed: {re}")

            if not url:
                if response_url:
                    async with httpx.AsyncClient() as client:
                        await client.post(response_url, json={
                            "text": f"Could not find an Amazon URL for *{raw}*. Try `/research {raw}` first, then paste the Amazon link into `/amazon-shopper`."
                        })
                return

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

    # Handle /amazon-shopper (direct URL or research-assisted product name)
    if command_name.lower() in ["/amazon-shopper"]:
        if not command_text:
            return {"text": "Please provide an Amazon URL or product name: `/amazon-shopper [url or product name]`"}
        background_tasks.add_task(process_shopper_tracking, command_text, channel_id, response_url)
        hint = "URL detected — tracking directly." if command_text.strip().lower().startswith("http") else "Product name detected — researching Amazon URL first..."
        return {"text": f"Initializing Amazon Shopper for *{command_text}*. {hint}"}

    # Handle /visual-research
    if command_name.lower() in ["/visual-research"]:
        if not command_text:
            return {"text": "Please provide a product name: `/visual-research [product name]`"}
        background_tasks.add_task(process_visual_research, command_text, response_url)
        return {"text": f"Visual Research initialized for *{command_text}*. Deep analysis in progress..."}

    # Default to researcher (/research)
    if not command_text:
        return {"text": "Please provide a query: `/research [product name]`"}

    background_tasks.add_task(process_research, command_text, response_url)
    return {"text": f"Agent Research initialized: *{command_text}*. Processing in background..."}

if __name__ == "__main__":
    import uvicorn
    # Use the port assigned by Cloud Run via environment variable
    port = int(os.environ.get("PORT", 8080))
    logger.info(f"Starting Dispatcher on port {port}")
    uvicorn.run("src.dispatcher:app", host="0.0.0.0", port=port, log_level="info")

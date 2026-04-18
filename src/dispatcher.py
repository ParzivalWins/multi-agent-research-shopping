import os
import httpx
import logging
from fastapi import FastAPI, Request, HTTPException
from pydantic import BaseModel
from datetime import datetime
import json
from urllib.parse import parse_qsl
from google.cloud import storage
from src.settings import settings
from src.slack_auth import verify_slack_request

BUCKET_NAME = settings.SHOPPER_STATE_BUCKET
RESEARCH_DIR = "research_log"

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Agent Dispatcher Gateway")

# Configurable env vars
# Configurable env vars - Updated to match current geminislackmulltiagentshop project URLs
RESEARCHER_URL = os.environ.get("RESEARCHER_URL", "https://researcher-372758856412.us-central1.run.app")
SHOPPER_URL = os.environ.get("SHOPPER_URL", "https://shopper-372758856412.us-central1.run.app")
VISUAL_RESEARCHER_URL = os.environ.get("VISUAL_RESEARCHER_URL", "https://visual-researcher-372758856412.us-central1.run.app")
JUDGE_URL = os.environ.get("JUDGE_URL", "https://judge-372758856412.us-central1.run.app")
SLACK_BOT_TOKEN = os.environ.get("SLACK_BOT_TOKEN") or os.environ.get("SLACK_BOT_USER_AUTH_TOKEN")
SLACK_SIGNING_SECRET = settings.SLACK_SIGNING_SECRET
SLACK_ALERT_CHANNEL = os.environ.get("SLACK_ALERT_CHANNEL") or os.environ.get("SHOPPER_ALERT_CHANNEL")
ENABLE_JUDGE_REVIEW = os.environ.get("ENABLE_JUDGE_REVIEW", "false").lower() == "true"

class ResearchRequest(BaseModel):
    query: str

from fastapi import BackgroundTasks

def _save_research_log(query: str, report: str):
    """Saves research findings to GCS for context sharing."""
    try:
        client = storage.Client()
        bucket = client.bucket(BUCKET_NAME)
        # Normalize name for filename
        clean_name = "".join(c for c in query if c.isalnum() or c in (" ", "-", "_")).strip().replace(" ", "_")
        blob = bucket.blob(f"{RESEARCH_DIR}/{clean_name}.json")
        data = {
            "query": query,
            "timestamp": datetime.utcnow().isoformat(),
            "report": report
        }
        blob.upload_from_string(json.dumps(data, indent=2), content_type="application/json")
        logger.info(f"Saved research report for: {query}")
    except Exception as e:
        logger.error(f"Failed to save research log: {e}")

def _get_latest_research(query: str) -> str:
    """Attempts to retrieve the latest research for a query/url for context injection."""
    try:
        client = storage.Client()
        bucket = client.bucket(BUCKET_NAME)
        clean_name = "".join(c for c in query if c.isalnum() or c in (" ", "-", "_")).strip().replace(" ", "_")
        blob = bucket.blob(f"{RESEARCH_DIR}/{clean_name}.json")
        if blob.exists():
            data = json.loads(blob.download_as_string())
            return data.get("report", "")
    except Exception as e:
        logger.error(f"Failed to fetch research log: {e}")
    return ""


async def _adk_run(client: httpx.AsyncClient, base_url: str, app_name: str, user_id: str, message: str) -> list:
    """Create a session then POST /run with the correct ADK Content schema."""
    session_resp = await client.post(
        f"{base_url}/apps/{app_name}/users/{user_id}/sessions",
        json={},
    )
    session_resp.raise_for_status()
    session_id = session_resp.json()["id"]

    run_resp = await client.post(f"{base_url}/run", json={
        "appName": app_name,
        "userId": user_id,
        "sessionId": session_id,
        "newMessage": {"role": "user", "parts": [{"text": message}]},
    })
    run_resp.raise_for_status()
    return run_resp.json()


def _extract_text(adk_response) -> str:
    """Extract the agent's plain-text reply from an ADK /run response."""
    if isinstance(adk_response, str):
        return adk_response
    if isinstance(adk_response, list):
        parts = []
        func_results = []
        for event in adk_response:
            if not isinstance(event, dict):
                continue
            content = event.get("content", {})
            if isinstance(content, dict):
                for p in content.get("parts", []):
                    if not isinstance(p, dict):
                        continue
                    # Prefer explicit model text
                    if p.get("text"):
                        parts.append(p["text"])
                    # Also capture tool/function response results
                    func_resp = p.get("functionResponse", {})
                    if func_resp:
                        result = func_resp.get("response", {}).get("result", "")
                        if result:
                            func_results.append(str(result))
            elif isinstance(event.get("text"), str):
                parts.append(event["text"])
        # Return model text if non-empty, otherwise fall back to tool results
        text = "\n".join(p for p in parts if p.strip())
        return text if text else "\n".join(func_results) if func_results else str(adk_response)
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


async def _post_to_slack_channel(text: str, channel: str | None = None, blocks: list | None = None):
    target_channel = channel or SLACK_ALERT_CHANNEL
    if not (SLACK_BOT_TOKEN and target_channel):
        return

    payload = {"channel": target_channel}
    if blocks:
        payload["blocks"] = blocks
    else:
        payload["text"] = text

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            await client.post(
                "https://slack.com/api/chat.postMessage",
                headers={
                    "Authorization": f"Bearer {SLACK_BOT_TOKEN}",
                    "Content-Type": "application/json",
                },
                json=payload,
            )
    except Exception as exc:
        logger.error(f"Failed to send Slack notification: {exc}")


async def _maybe_alert_scrape_failure(agent_name: str, command_text: str, response_text: str):
    if "SCRAPE_FAILURE" not in response_text and "Failed:" not in response_text:
        return
    await _post_to_slack_channel(
        text=(
            f"SCRAPE_FAILURE detected from *{agent_name}*.\n"
            f"Query: `{command_text}`\n"
            f"Response: {response_text[:1000]}"
        )
    )


async def _judge_response(command_text: str, response_text: str, channel_id: str = "slack-user") -> str:
    if not ENABLE_JUDGE_REVIEW or not response_text.strip():
        return response_text

    judge_prompt = (
        "Review the following agent response for accuracy, clarity, and actionability. "
        "If it is already high quality, lightly polish it. If it is weak, rewrite it concisely.\n\n"
        f"[User Request]\n{command_text}\n\n"
        f"[Agent Response]\n{response_text}"
    )
    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            events = await _adk_run(client, JUDGE_URL, "judge_agent", channel_id, judge_prompt)
            judged_text = _extract_text(events).strip()
            return judged_text or response_text
    except Exception as exc:
        logger.error(f"Judge review failed, falling back to original response: {exc}")
        return response_text


@app.get("/health")
async def health():
    return {
        "status": "ok",
        "services": {
            "researcher_url": RESEARCHER_URL,
            "shopper_url": SHOPPER_URL,
            "visual_researcher_url": VISUAL_RESEARCHER_URL,
            "judge_url": JUDGE_URL,
        },
        "features": {
            "judge_review_enabled": ENABLE_JUDGE_REVIEW,
            "slack_alert_channel_configured": bool(SLACK_ALERT_CHANNEL),
            "slack_signing_secret_configured": bool(SLACK_SIGNING_SECRET),
        },
    }


async def process_research(command_text: str, response_url: str):
    logger.info(f"Background task: Forwarding query to Research Agent: {command_text}")
    try:
        async with httpx.AsyncClient(timeout=300.0) as client:
            result = await _adk_run(client, RESEARCHER_URL, "researcher_agent", "slack-user", command_text)
            extracted_text = _extract_text(result)
            extracted_text = await _judge_response(command_text, extracted_text)
            text_result = f"*Research Results:*\n{extracted_text}"
            # Persist for A2A handoff context
            _save_research_log(command_text, extracted_text)
            await _maybe_alert_scrape_failure("researcher_agent", command_text, extracted_text)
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
        async with httpx.AsyncClient(timeout=120.0) as client:
            result = await _adk_run(client, VISUAL_RESEARCHER_URL, "visual_researcher_agent", "slack-user", command_text)
            extracted_text = _extract_text(result)
            extracted_text = await _judge_response(command_text, extracted_text)
            text_result = f"*Visual Research Results:*\n{extracted_text}"
            # Persist for A2A handoff context
            _save_research_log(command_text, extracted_text)
            await _maybe_alert_scrape_failure("visual_researcher_agent", command_text, extracted_text)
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
            # Research-assisted path: ask researcher to find the Amazon URL and current price
            logger.info(f"Product name detected, consulting researcher for: {raw}")
            url = None
            hint_price = None
            try:
                async with httpx.AsyncClient(timeout=120.0) as research_client:
                    research_events = await _adk_run(
                        research_client, RESEARCHER_URL, "researcher_agent", "slack-user",
                        f"Find the Amazon product URL and current price for: {raw}. Return the URL first then the price if found."
                    )
                    research_text = _extract_text(research_events)
                    import re
                    # URL extraction
                    amazon_urls = re.findall(r'https?://(?:www\.)?amazon\.com/[^\s>"\']+', research_text)
                    if amazon_urls:
                        url = amazon_urls[0].rstrip(".,;)")
                        logger.info(f"Researcher found Amazon URL: {url}")
                    
                    # Price hint extraction - support $549 or $549.99
                    # We look for a number that follows context clues like '$', 'price', 'at', 'around', 'about'
                    price_matches = re.findall(r'(?:\$|price|at|for|around|about|approximate?ly?)\s*\$?(\d[\d,]*\.?\d{0,2})', research_text, re.IGNORECASE)
                    if price_matches:
                        try:
                            # Use the last match if multiple found, as it's often the 'current' one
                            price_str = price_matches[-1].replace(",", "")
                            if price_str.strip():
                                hint_price = float(price_str)
                                logger.info(f"Researcher provided hint_price: ${hint_price}")
                        except ValueError:
                            pass
            except Exception as re_err:
                logger.error(f"Researcher lookup failed: {re_err}")

            if not url:
                if response_url:
                    async with httpx.AsyncClient() as client:
                        await client.post(response_url, json={
                            "text": f"Could not find an Amazon URL for *{raw}*. Try `/research {raw}` first, then paste the Amazon link into `/amazon-shopper`."
                        })
                return


        # Fetch research context if it exists
        research_context = _get_latest_research(raw)
        shopper_prompt = f"Start tracking {url} for channel {channel_id}"
        if hint_price:
            shopper_prompt += f" with hint_price: {hint_price}"
        
        if research_context:
            shopper_prompt = f"Using this research context:\n{research_context}\n\n{shopper_prompt}"

        async with httpx.AsyncClient(timeout=180.0) as client:
            logger.info(f"Connecting to Shopper Agent at {SHOPPER_URL}...")
            events = await _adk_run(client, SHOPPER_URL, "shopper_agent", "slack-user", shopper_prompt)
            result_text = _extract_text(events)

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
        logger.error(f"Failed to start tracking for {url}: {e!r}", exc_info=True)
        if response_url:
            async with httpx.AsyncClient() as client:
                error_msg = f"Failed to start tracking: {e!r}"
                if "TimeoutException" in str(type(e)):
                    error_msg = f"⏳ Tracking request timed out after 180s. The product search is taking longer than expected. Please try again in a few minutes or provide a direct Amazon URL."
                await client.post(response_url, json={"text": error_msg})

async def process_review(command_text: str, channel_id: str, response_url: str):
    logger.info(f"Background task: Running Judge Review for {command_text}")
    try:
        # 1. Get Research context
        research_context = _get_latest_research(command_text)
        if not research_context:
            text_result = f"No research report found for *{command_text}*. Please run `/research {command_text}` first."
        else:
            # 2. Get Shopper state
            client = storage.Client()
            bucket = client.bucket(BUCKET_NAME)
            blob = bucket.blob("shopper_state.json")
            shopper_data = {}
            if blob.exists():
                shopper_data = json.loads(blob.download_as_string())
            
            # Filter shopper data for this channel
            channel_tracking = {url: d for url, d in shopper_data.items() if d.get("channel") == channel_id}
            shopper_state_str = json.dumps(channel_tracking, indent=2) if channel_tracking else "No items currently being tracked in this channel."

            # 3. Call Judge
            judge_prompt = (
                f"Please review the following case:\n\n"
                f"[Research Report]:\n{research_context}\n\n"
                f"[Shopper State]:\n{shopper_state_str}"
            )
            
            async with httpx.AsyncClient(timeout=60.0) as client:
                events = await _adk_run(client, JUDGE_URL, "judge_agent", "slack-user", judge_prompt)
                extracted_text = _extract_text(events)
                text_result = f"*⚖️ Judge Verdict:*\n{extracted_text}"

    except Exception as e:
        logger.error(f"Failed to perform review: {e}")
        text_result = f"Judge Review failed: {e}"

    if response_url:
        try:
            async with httpx.AsyncClient() as client:
                await client.post(response_url, json={"text": text_result})
        except Exception as e:
            logger.error(f"Failed to push judge result to response_url: {e}")

@app.post("/trigger/daily-shopper")
async def trigger_daily_shopper(background_tasks: BackgroundTasks):
    """
    Endpoint triggered daily via Google Cloud Scheduler (9 AM Pacific).
    Calls the Shopper Agent's check_prices tool, pushes price-change alerts
    to each product's tracking channel, and posts a run summary to
    SHOPPER_ALERT_CHANNEL (if configured).
    """
    logger.info("Received daily shopper trigger from Cloud Scheduler")

    async def run_daily_checks():
        import json
        from datetime import datetime
        alerts = []
        try:
            async with httpx.AsyncClient(timeout=120.0) as shopper_client:
                events = await _adk_run(shopper_client, SHOPPER_URL, "shopper_agent", "system", "Check prices")
                raw_text = _extract_text(events)
                try:
                    alerts = json.loads(raw_text)
                except Exception:
                    logger.warning(f"Could not parse Shopper Agent response as JSON: {raw_text!r}")
                    alerts = []
        except Exception as e:
            logger.error(f"Failed to communicate with Shopper Agent for daily checks: {e}")
            alerts = []

        if not SLACK_BOT_TOKEN:
            logger.error("SLACK_BOT_TOKEN is not set. Cannot send daily alerts.")
            return

        slack_headers = {
            "Authorization": f"Bearer {SLACK_BOT_TOKEN}",
            "Content-Type": "application/json"
        }
        run_time = datetime.now().strftime("%B %d, %Y at %I:%M %p")

        async with httpx.AsyncClient() as client:
            # Send per-product price change alerts to each tracking channel
            for alert in alerts:
                channel = alert.get("channel")
                message = alert.get("message")
                url = alert.get("url", "")
                if not (channel and message):
                    continue
                try:
                    blocks = [
                        {"type": "section", "text": {"type": "mrkdwn", "text": message}},
                        {
                            "type": "actions",
                            "elements": [{
                                "type": "button",
                                "text": {"type": "plain_text", "text": "Stop Tracking"},
                                "style": "danger",
                                "value": url,
                                "action_id": "stop_tracking_action"
                            }]
                        }
                    ]
                    await client.post(
                        "https://slack.com/api/chat.postMessage",
                        headers=slack_headers,
                        json={"channel": channel, "blocks": blocks}
                    )
                    logger.info(f"Sent price alert for {url} to {channel}")
                except Exception as e:
                    logger.error(f"Failed to send alert to {channel}: {e}")

            # Send a daily run summary to SHOPPER_ALERT_CHANNEL if configured
            summary_channel = os.environ.get("SHOPPER_ALERT_CHANNEL")
            if summary_channel:
                if alerts:
                    summary = (
                        f"📊 *Daily Price Check — {run_time}*\n"
                        f"✅ Sent *{len(alerts)}* price change alert(s) to tracked channels."
                    )
                else:
                    summary = (
                        f"📊 *Daily Price Check — {run_time}*\n"
                        f"✅ All tracked products are at their last-known price. No changes detected."
                    )
                try:
                    await client.post(
                        "https://slack.com/api/chat.postMessage",
                        headers=slack_headers,
                        json={"channel": summary_channel, "text": summary}
                    )
                    logger.info(f"Sent daily summary to {summary_channel}")
                except Exception as e:
                    logger.error(f"Failed to send daily summary: {e}")

    background_tasks.add_task(run_daily_checks)
    return {"status": "Daily check triggered"}

@app.post("/slack/events")
async def slack_events(request: Request, background_tasks: BackgroundTasks):
    """Handle Slack events and URL verification"""
    content_type = request.headers.get("content-type", "")
    raw_body = await request.body()

    if not verify_slack_request(
        signing_secret=SLACK_SIGNING_SECRET,
        headers=request.headers,
        body=raw_body,
    ):
        raise HTTPException(status_code=401, detail="Slack signature verification failed")

    if "application/json" in content_type:
        try:
            data = json.loads(raw_body.decode("utf-8") or "{}")
        except Exception:
            raise HTTPException(status_code=400, detail="Invalid JSON body")

        if data.get("type") == "url_verification":
            return {"challenge": data.get("challenge")}

        if "payload" in data:
            payload = json.loads(data["payload"])
            if payload.get("type") == "block_actions":
                for action in payload.get("actions", []):
                    if action.get("action_id") == "stop_tracking_action":
                        url_to_stop = action.get("value")
                        async with httpx.AsyncClient(timeout=30.0) as shopper_client:
                            events = await _adk_run(
                                shopper_client,
                                SHOPPER_URL,
                                "shopper_agent",
                                "slack-user",
                                f"Stop tracking {url_to_stop}",
                            )
                            result_msg = _extract_text(events)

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
        data = dict(parse_qsl(raw_body.decode("utf-8"), keep_blank_values=True))

        if "payload" in data:
            payload = json.loads(data["payload"])
            if payload.get("type") == "block_actions":
                for action in payload.get("actions", []):
                    if action.get("action_id") == "stop_tracking_action":
                        url_to_stop = action.get("value")
                        async with httpx.AsyncClient(timeout=30.0) as shopper_client:
                            events = await _adk_run(
                                shopper_client,
                                SHOPPER_URL,
                                "shopper_agent",
                                "slack-user",
                                f"Stop tracking {url_to_stop}",
                            )
                            result_msg = _extract_text(events)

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
    if command_name.lower() in ["/amazon-shopper", "/amazon-shopping"]:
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

    # Handle /review
    if command_name.lower() in ["/review"]:
        if not command_text:
            return {"text": "Please provide a query: `/review [product name]`"}
        background_tasks.add_task(process_review, command_text, channel_id, response_url)
        return {"text": f"Judge Review initialized for *{command_text}*. Auditing research vs shopper state..."}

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

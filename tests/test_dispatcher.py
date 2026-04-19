import pytest
import time
import hmac
import hashlib
from unittest.mock import patch, MagicMock, AsyncMock
from fastapi.testclient import TestClient
import src.dispatcher as dispatcher
from src.dispatcher import app

client = TestClient(app)

@patch("src.dispatcher.SLACK_SIGNING_SECRET", None)
def test_slack_events_url_verification():
    response = client.post("/slack/events", json={"type": "url_verification", "challenge": "test_challenge"})
    assert response.status_code == 200
    assert response.json() == {"challenge": "test_challenge"}

def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"

@patch("src.dispatcher.SLACK_SIGNING_SECRET", None)
@patch("src.dispatcher.process_shopper_tracking")
def test_slack_events_amazon_shopper(mock_process):
    response = client.post(
        "/slack/events",
        data={
            "command": "/Amazon-Shopper",
            "text": "https://amazon.com/item",
            "channel_id": "C123",
            "response_url": "https://hooks.slack.com/response"
        },
        headers={"Content-Type": "application/x-www-form-urlencoded"}
    )
    assert response.status_code == 200
    assert "Initializing Amazon Shopper" in response.json()["text"]
    mock_process.assert_called_once()

@patch("src.dispatcher.SLACK_SIGNING_SECRET", None)
@patch("src.dispatcher.httpx.AsyncClient.post")
@patch("src.dispatcher.SLACK_BOT_TOKEN", "fake_token")
def test_trigger_daily_shopper(mock_post):
    import httpx
    import json
    # mock the shopper client post, which now expects a JSON string in res.json()
    mock_res = MagicMock()
    mock_res.json.return_value = json.dumps([{"channel": "C123", "message": "Price dropped!", "url": "http://amazon.com"}])
    mock_post.return_value = mock_res

    response = client.post("/trigger/daily-shopper")
    assert response.status_code == 200
    assert response.json() == {"status": "Daily check triggered"}
    # Background task fires the mock post internally

@patch("src.dispatcher.SLACK_SIGNING_SECRET", None)
@patch("src.dispatcher.httpx.AsyncClient.post")
def test_slack_events_stop_tracking_interaction(mock_post):
    import json
    session_res = MagicMock()
    session_res.raise_for_status.return_value = None
    session_res.json.return_value = {"id": "session123"}
    run_res = MagicMock()
    run_res.raise_for_status.return_value = None
    run_res.json.return_value = [{"content": {"parts": [{"text": "Stopped tracking"}]}}]
    response_res = MagicMock()
    response_res.raise_for_status.return_value = None
    mock_post.side_effect = [session_res, run_res, response_res]

    payload = {
        "type": "block_actions",
        "actions": [{"action_id": "stop_tracking_action", "value": "http://amazon.com/item"}],
        "response_url": "https://hooks.slack.com/response"
    }

    response = client.post(
        "/slack/events",
        data={"payload": json.dumps(payload)},
        headers={"Content-Type": "application/x-www-form-urlencoded"}
    )

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}

@patch("src.dispatcher.SLACK_SIGNING_SECRET", "secret")
def test_slack_signature_verification_failure():
    response = client.post(
        "/slack/events",
        data={"command": "/research", "text": "mac mini"},
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    assert response.status_code == 401

@patch("src.dispatcher.SLACK_SIGNING_SECRET", "secret")
def test_slack_signature_verification_success():
    body = "command=%2Fresearch&text=mac+mini"
    timestamp = str(int(time.time()))
    signature = "v0=" + hmac.new(
        b"secret",
        f"v0:{timestamp}:{body}".encode(),
        hashlib.sha256,
    ).hexdigest()

    response = client.post(
        "/slack/events",
        content=body,
        headers={
            "Content-Type": "application/x-www-form-urlencoded",
            "X-Slack-Request-Timestamp": timestamp,
            "X-Slack-Signature": signature,
        },
    )
    assert response.status_code == 200


@pytest.mark.asyncio
@patch("src.dispatcher.httpx.AsyncClient.post", new_callable=AsyncMock)
@patch("src.dispatcher._adk_run", new_callable=AsyncMock)
async def test_process_shopper_tracking_direct_url_without_hint(mock_adk_run, mock_post):
    mock_adk_run.return_value = [{"content": {"parts": [{"text": "Now tracking https://amazon.com/item. Current price: $19.99."}]}}]

    await dispatcher.process_shopper_tracking(
        "https://amazon.com/item",
        "C123",
        "https://hooks.slack.com/response",
    )

    mock_adk_run.assert_awaited_once()
    shopper_prompt = mock_adk_run.await_args.args[4]
    assert shopper_prompt == "Start tracking https://amazon.com/item for channel C123"
    mock_post.assert_awaited()

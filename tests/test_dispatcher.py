import pytest
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient
from src.dispatcher import app

client = TestClient(app)

def test_slack_events_url_verification():
    response = client.post("/slack/events", json={"type": "url_verification", "challenge": "test_challenge"})
    assert response.status_code == 200
    assert response.json() == {"challenge": "test_challenge"}

@patch("src.dispatcher.httpx.AsyncClient.post")
def test_slack_events_amazon_shopper(mock_post):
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

    # Process gets called in background, but the background_tasks mechanism works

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

@patch("src.dispatcher.httpx.AsyncClient.post")
def test_slack_events_stop_tracking_interaction(mock_post):
    import json
    mock_res = MagicMock()
    mock_res.status_code = 200
    mock_res.json.return_value = {"id": "session123"}
    mock_post.return_value = mock_res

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

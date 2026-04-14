import pytest
from unittest.mock import MagicMock, patch
from visual_researcher_agent.agent import take_product_screenshot, visual_product_research

@patch("visual_researcher_agent.agent.ApifyClient")
@patch("visual_researcher_agent.agent.settings")
def test_take_product_screenshot_success(mock_settings, mock_apify_client):
    # Setup
    mock_settings.APIFY_API_TOKEN = "fake_token"
    mock_client_instance = MagicMock()
    mock_apify_client.return_value = mock_client_instance
    
    mock_run = {"defaultKeyValueStoreId": "kv_123"}
    mock_client_instance.actor().call.return_value = mock_run
    
    # Execute
    url = "https://example.com/product"
    result = take_product_screenshot(url)
    
    # Verify
    assert "Screenshot captured successfully" in result
    assert "kv_123" in result
    mock_client_instance.actor.assert_called_with("apify/screenshot-url")

@patch("visual_researcher_agent.agent.ApifyClient")
@patch("visual_researcher_agent.agent.settings")
def test_take_product_screenshot_failure(mock_settings, mock_apify_client):
    # Setup
    mock_settings.APIFY_API_TOKEN = "fake_token"
    mock_client_instance = MagicMock()
    mock_apify_client.return_value = mock_client_instance
    mock_client_instance.actor().call.side_effect = Exception("API Error")
    
    # Execute
    result = take_product_screenshot("https://example.com")
    
    # Verify
    assert "Failed to capture screenshot" in result
    assert "Site Structure Changes" in result

@patch("visual_researcher_agent.agent.ApifyClient")
@patch("visual_researcher_agent.agent.settings")
def test_visual_product_research_success(mock_settings, mock_apify_client):
    # Setup
    mock_settings.APIFY_API_TOKEN = "fake_token"
    mock_client_instance = MagicMock()
    mock_apify_client.return_value = mock_client_instance
    
    # Mock first actor call (Google Search)
    mock_run_1 = {"defaultDatasetId": "ds_1"}
    # Mock second actor call (Amazon Search)
    mock_run_2 = {"defaultDatasetId": "ds_2"}
    
    mock_client_instance.actor().call.side_effect = [mock_run_1, mock_run_2]
    
    # Mock dataset iteration
    mock_client_instance.dataset().iterate_items.side_effect = [
        [{"organicResults": [{"title": "Review 1", "description": "Desc 1", "url": "url1"}]}],
        [{"organicResults": [{"title": "Amazon Item", "description": "Amazon Desc", "url": "amazon_url"}]}]
    ]
    
    # Execute
    result = visual_product_research("Bose Headphones")
    
    # Verify
    assert "Review 1" in result
    assert "Amazon Item" in result
    assert "--- Amazon Listings ---" in result

@patch("visual_researcher_agent.agent.ApifyClient")
@patch("visual_researcher_agent.agent.settings")
def test_visual_product_research_partial_failure(mock_settings, mock_apify_client):
    # Setup
    mock_settings.APIFY_API_TOKEN = "fake_token"
    mock_client_instance = MagicMock()
    mock_apify_client.return_value = mock_client_instance
    
    # First call fails, second succeeds
    mock_client_instance.actor().call.side_effect = [Exception("Search Failed"), {"defaultDatasetId": "ds_2"}]
    mock_client_instance.dataset().iterate_items.return_value = [{"organicResults": [{"title": "Amazon Only", "url": "url2"}]}]
    
    # Execute
    result = visual_product_research("Bose Headphones")
    
    # Verify
    assert "Amazon Only" in result
    # Even if first part failed, we should get results from the second part

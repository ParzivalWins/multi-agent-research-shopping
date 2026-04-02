import pytest
from unittest.mock import patch, MagicMock
from tools.amazon_scraper import get_amazon_price

def test_get_amazon_price_success():
    with patch("tools.amazon_scraper.ApifyClient") as MockClient:
        mock_client_instance = MockClient.return_value

        # Mock the run call
        mock_run = {"defaultDatasetId": "test_dataset_id"}
        mock_client_instance.actor.return_value.call.return_value = mock_run

        # Mock the dataset items
        mock_dataset = MagicMock()
        mock_dataset.list_items.return_value.items = [{"price": 49.99}]
        mock_client_instance.dataset.return_value = mock_dataset

        price = get_amazon_price("https://www.amazon.com/dp/B0GJTFXNRX", "fake_token")

        assert price == 49.99

def test_get_amazon_price_missing_token():
    # Ensure no environment variable
    with patch.dict("os.environ", clear=True):
        price = get_amazon_price("https://www.amazon.com/dp/B0GJTFXNRX")
        assert price is None

def test_get_amazon_price_no_items():
    with patch("tools.amazon_scraper.ApifyClient") as MockClient:
        mock_client_instance = MockClient.return_value

        mock_run = {"defaultDatasetId": "test_dataset_id"}
        mock_client_instance.actor.return_value.call.return_value = mock_run

        mock_dataset = MagicMock()
        mock_dataset.list_items.return_value.items = []
        mock_client_instance.dataset.return_value = mock_dataset

        price = get_amazon_price("https://www.amazon.com/dp/B0GJTFXNRX", "fake_token")

        assert price is None

def test_get_amazon_price_no_price_key():
    with patch("tools.amazon_scraper.ApifyClient") as MockClient:
        mock_client_instance = MockClient.return_value

        mock_run = {"defaultDatasetId": "test_dataset_id"}
        mock_client_instance.actor.return_value.call.return_value = mock_run

        mock_dataset = MagicMock()
        mock_dataset.list_items.return_value.items = [{"title": "Product Title"}] # Missing price
        mock_client_instance.dataset.return_value = mock_dataset

        price = get_amazon_price("https://www.amazon.com/dp/B0GJTFXNRX", "fake_token")

        assert price is None

def test_get_amazon_price_exception():
    with patch("tools.amazon_scraper.ApifyClient") as MockClient:
        mock_client_instance = MockClient.return_value
        mock_client_instance.actor.return_value.call.side_effect = Exception("API failure")

        price = get_amazon_price("https://www.amazon.com/dp/B0GJTFXNRX", "fake_token")

        assert price is None

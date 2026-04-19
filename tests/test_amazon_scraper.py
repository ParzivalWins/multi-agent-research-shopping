import unittest
from unittest.mock import patch, MagicMock
import os
import re
from typing import Optional

from tools.amazon_scraper import (
    get_amazon_price,
    _extract_price,
    _normalize_amazon_url
)

# Mock logger to avoid spam
import logging
logging.basicConfig(level=logging.ERROR)

class TestAmazonScraper(unittest.TestCase):

    def test_normalize_amazon_url(self):
        url = "https://www.amazon.com/Product-Name/dp/B0BTJWJB7P/ref=sr_1_1?keywords=test"
        expected = "https://www.amazon.com/dp/B0BTJWJB7P"
        self.assertEqual(_normalize_amazon_url(url), expected)

    def test_extract_price_direct(self):
        item = {"currentPrice": 49.99}
        self.assertEqual(_extract_price(item), 49.99)
        
        item = {"price": "39.00"}
        self.assertEqual(_extract_price(item), 39.00)

    def test_extract_price_nested_offers(self):
        item = {
            "offers": [
                {"price": 699.99}
            ]
        }
        self.assertEqual(_extract_price(item), 699.99)

    def test_extract_price_strings(self):
        item = {"price_string": "$1,299.00"}
        self.assertEqual(_extract_price(item), 1299.00)
        
        item = {"priceFormatted": "£45.50"}
        self.assertEqual(_extract_price(item), 45.50)

    @patch("tools.amazon_scraper.PRICE_BACKEND", "grounding")
    @patch("tools.amazon_scraper.get_price_via_grounding")
    def test_grounding_success(self, mock_grounding):
        mock_grounding.return_value = 799.00
        price = get_amazon_price("https://www.amazon.com/dp/B0FQFHVZYL")
        self.assertEqual(price, 799.00)

    @patch("tools.amazon_scraper.PRICE_BACKEND", "grounding")
    @patch("tools.amazon_scraper.get_price_via_grounding")
    def test_grounding_preserves_slugged_url(self, mock_grounding):
        mock_grounding.return_value = 259.00

        url = "https://www.amazon.com/DJI-Lightweight-Foldable-ActiveTrack-Omnidirectional/dp/B0FJ1S18HF"
        price = get_amazon_price(url)

        self.assertEqual(price, 259.00)
        mock_grounding.assert_called_once_with(url, hint_price=None)

    @patch("tools.amazon_scraper.PRICE_BACKEND", "grounding")
    @patch("tools.amazon_scraper.get_price_via_grounding")
    @patch("tools.amazon_scraper.ApifyClient")
    def test_grounding_fallback_to_apify(self, mock_client_cls, mock_grounding):
        mock_grounding.return_value = None
        
        mock_client = mock_client_cls.return_value
        mock_run = {"defaultDatasetId": "ds_1"}
        mock_client.actor.return_value.call.return_value = mock_run
        
        mock_dataset = MagicMock()
        mock_dataset.iterate_items.return_value = [{"price": 699.99}]
        mock_client.dataset.return_value = mock_dataset
        
        price = get_amazon_price("https://www.amazon.com/dp/B0FQFHVZYL", "fake_token")
        self.assertEqual(price, 699.99)

    @patch("tools.amazon_scraper.PRICE_BACKEND", "grounding")
    @patch("tools.amazon_scraper.get_price_via_grounding")
    @patch("tools.amazon_scraper.ApifyClient")
    def test_grounding_fallback_survives_missing_amazon_actor(self, mock_client_cls, mock_grounding):
        mock_grounding.return_value = None

        mock_client = mock_client_cls.return_value
        mock_client.actor.side_effect = [
            MagicMock(call=MagicMock(side_effect=Exception("Actor with this name was not found"))),
            MagicMock(call=MagicMock(return_value={"defaultDatasetId": "ds_generic"})),
        ]

        mock_dataset = MagicMock()
        mock_dataset.iterate_items.return_value = [{"price": 549.99}]
        mock_client.dataset.return_value = mock_dataset

        price = get_amazon_price("https://www.amazon.com/dp/B0FQFHVZYL", "fake_token")

        self.assertEqual(price, 549.99)

    @patch("tools.amazon_scraper.PRICE_BACKEND", "apify")
    @patch("tools.amazon_scraper.ApifyClient")
    def test_apify_direct_success(self, mock_client_cls):
        mock_client = mock_client_cls.return_value
        mock_run = {"defaultDatasetId": "ds_2"}
        mock_client.actor.return_value.call.return_value = mock_run
        
        mock_dataset = MagicMock()
        mock_dataset.iterate_items.return_value = [{"currentPrice": 49.99}]
        mock_client.dataset.return_value = mock_dataset
        
        price = get_amazon_price("https://www.amazon.com/dp/B0FQFHVZYL", "fake_token")
        self.assertEqual(price, 49.99)
        
        # Verify schema
        call_args = mock_client.actor.return_value.call.call_args
        self.assertIn("asinList", call_args[1]["run_input"])

if __name__ == "__main__":
    unittest.main()

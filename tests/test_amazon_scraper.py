import pytest
from unittest.mock import patch, MagicMock
from tools.amazon_scraper import (
    get_amazon_price,
    _normalize_amazon_url,
    _extract_price,
)


# ---------------------------------------------------------------------------
# _normalize_amazon_url tests
# ---------------------------------------------------------------------------


def test_normalize_strips_seo_slug():
    url = "https://www.amazon.com/Apple-Multisport-Smartwatch-Satellite-Communications/dp/B0FQFHVZYL?ref=blah"
    assert _normalize_amazon_url(url) == "https://www.amazon.com/dp/B0FQFHVZYL"


def test_normalize_already_canonical():
    url = "https://www.amazon.com/dp/B0FQFHVZYL"
    assert _normalize_amazon_url(url) == url


def test_normalize_gp_product_url():
    url = "https://www.amazon.com/gp/product/B0GJTFXNRX"
    assert _normalize_amazon_url(url) == "https://www.amazon.com/dp/B0GJTFXNRX"


def test_normalize_unknown_format_passthrough():
    url = "https://www.amazon.com/some-other-path"
    assert _normalize_amazon_url(url) == url


# ---------------------------------------------------------------------------
# _extract_price tests
# ---------------------------------------------------------------------------


def test_extract_price_from_price_key():
    assert _extract_price({"price": 49.99}) == 49.99


def test_extract_price_from_sale_price():
    assert _extract_price({"sale_price": 39.0}) == 39.0


def test_extract_price_from_price_string():
    assert _extract_price({"price_string": "$699.99"}) == 699.99


def test_extract_price_missing():
    assert _extract_price({"title": "Product"}) is None


# ---------------------------------------------------------------------------
# get_amazon_price integration tests (mocked)
# ---------------------------------------------------------------------------


def test_get_amazon_price_success():
    with patch("tools.amazon_scraper.ApifyClient") as MockClient:
        mock_client_instance = MockClient.return_value

        mock_run = {"defaultDatasetId": "test_dataset_id"}
        mock_client_instance.actor.return_value.call.return_value = mock_run

        mock_dataset = MagicMock()
        mock_dataset.list_items.return_value.items = [{"price": 49.99}]
        mock_client_instance.dataset.return_value = mock_dataset

        price = get_amazon_price("https://www.amazon.com/dp/B0GJTFXNRX", "fake_token")

        assert price == 49.99


def test_get_amazon_price_missing_token():
    with patch.dict("os.environ", clear=True):
        price = get_amazon_price("https://www.amazon.com/dp/B0GJTFXNRX")
        assert price is None


def test_get_amazon_price_no_items_falls_back():
    """When scraply returns nothing, the fallback actor should be tried."""
    with patch("tools.amazon_scraper.ApifyClient") as MockClient:
        mock_client_instance = MockClient.return_value

        # First two calls (scraply attempts) return empty items
        # Third call (junglee) returns a price
        scraply_run = {"defaultDatasetId": "ds_scraply"}
        junglee_run = {"defaultDatasetId": "ds_junglee"}

        mock_client_instance.actor.return_value.call.side_effect = [
            scraply_run,  # scraply attempt 1
            junglee_run,  # junglee fallback
        ]

        empty_dataset = MagicMock()
        empty_dataset.list_items.return_value.items = []

        junglee_dataset = MagicMock()
        junglee_dataset.list_items.return_value.items = [{"price": 699.99}]

        mock_client_instance.dataset.side_effect = lambda ds_id: (
            junglee_dataset if ds_id == "ds_junglee" else empty_dataset
        )

        price = get_amazon_price("https://www.amazon.com/dp/B0FQFHVZYL", "fake_token")
        assert price == 699.99


def test_get_amazon_price_no_price_key():
    with patch("tools.amazon_scraper.ApifyClient") as MockClient:
        mock_client_instance = MockClient.return_value

        mock_run = {"defaultDatasetId": "test_dataset_id"}
        mock_client_instance.actor.return_value.call.return_value = mock_run

        mock_dataset = MagicMock()
        mock_dataset.list_items.return_value.items = [{"title": "Product Title"}]
        mock_client_instance.dataset.return_value = mock_dataset

        price = get_amazon_price("https://www.amazon.com/dp/B0GJTFXNRX", "fake_token")

        # All actors return items without price → None
        assert price is None


def test_get_amazon_price_exception():
    with patch("tools.amazon_scraper.ApifyClient") as MockClient:
        mock_client_instance = MockClient.return_value
        mock_client_instance.actor.return_value.call.side_effect = Exception("API failure")

        price = get_amazon_price("https://www.amazon.com/dp/B0GJTFXNRX", "fake_token")

        assert price is None

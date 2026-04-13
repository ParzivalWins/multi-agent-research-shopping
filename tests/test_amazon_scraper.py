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
# get_amazon_price: grounding backend tests
# ---------------------------------------------------------------------------


@patch("tools.amazon_scraper.PRICE_BACKEND", "grounding")
@patch("tools.amazon_scraper.get_price_via_grounding")
def test_grounding_success_skips_apify(mock_grounding):
    """When grounding returns a price, Apify is never called."""
    mock_grounding.return_value = 799.00
    price = get_amazon_price("https://www.amazon.com/dp/B0FQFHVZYL", "fake_token")
    assert price == 799.00
    mock_grounding.assert_called_once_with("https://www.amazon.com/dp/B0FQFHVZYL")


@patch("tools.amazon_scraper.PRICE_BACKEND", "grounding")
@patch("tools.amazon_scraper.get_price_via_grounding")
@patch("tools.amazon_scraper.ApifyClient")
def test_grounding_fails_falls_back_to_apify(mock_client_cls, mock_grounding):
    """When grounding returns None, falls back to Apify actors."""
    mock_grounding.return_value = None

    mock_client = mock_client_cls.return_value
    mock_run = {"defaultDatasetId": "ds_1"}
    mock_client.actor.return_value.call.return_value = mock_run

    mock_dataset = MagicMock()
    mock_dataset.list_items.return_value.items = [{"price": 699.99}]
    mock_client.dataset.return_value = mock_dataset

    price = get_amazon_price("https://www.amazon.com/dp/B0FQFHVZYL", "fake_token")
    assert price == 699.99


@patch("tools.amazon_scraper.PRICE_BACKEND", "apify")
@patch("tools.amazon_scraper.get_price_via_grounding")
@patch("tools.amazon_scraper.ApifyClient")
def test_apify_backend_skips_grounding(mock_client_cls, mock_grounding):
    """When PRICE_BACKEND=apify, grounding is never called."""
    mock_client = mock_client_cls.return_value
    mock_run = {"defaultDatasetId": "ds_1"}
    mock_client.actor.return_value.call.return_value = mock_run

    mock_dataset = MagicMock()
    mock_dataset.list_items.return_value.items = [{"price": 49.99}]
    mock_client.dataset.return_value = mock_dataset

    price = get_amazon_price("https://www.amazon.com/dp/B0GJTFXNRX", "fake_token")
    assert price == 49.99
    mock_grounding.assert_not_called()


# ---------------------------------------------------------------------------
# get_amazon_price: Apify-level tests (mocked)
# ---------------------------------------------------------------------------


@patch("tools.amazon_scraper.PRICE_BACKEND", "apify")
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


@patch("tools.amazon_scraper.PRICE_BACKEND", "apify")
def test_get_amazon_price_missing_token():
    with patch.dict("os.environ", clear=True):
        price = get_amazon_price("https://www.amazon.com/dp/B0GJTFXNRX")
        assert price is None


@patch("tools.amazon_scraper.PRICE_BACKEND", "apify")
def test_get_amazon_price_ecommerce_tool_returns_price():
    """apify/e-commerce-scraping-tool uses detailsUrls and returns a price."""
    with patch("tools.amazon_scraper.ApifyClient") as MockClient:
        mock_client_instance = MockClient.return_value

        run = {"defaultDatasetId": "ds_ecommerce"}
        mock_client_instance.actor.return_value.call.return_value = run

        dataset = MagicMock()
        dataset.list_items.return_value.items = [{"finalPrice": 699.99}]
        mock_client_instance.dataset.return_value = dataset

        price = get_amazon_price("https://www.amazon.com/dp/B0FQFHVZYL", "fake_token")
        assert price == 699.99
        # Verify correct actor and input key were used
        call_args = mock_client_instance.actor.return_value.call.call_args
        assert call_args[1]["run_input"].get("detailsUrls") is not None


@patch("tools.amazon_scraper.PRICE_BACKEND", "apify")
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


@patch("tools.amazon_scraper.PRICE_BACKEND", "apify")
def test_get_amazon_price_exception():
    with patch("tools.amazon_scraper.ApifyClient") as MockClient:
        mock_client_instance = MockClient.return_value
        mock_client_instance.actor.return_value.call.side_effect = Exception("API failure")

        price = get_amazon_price("https://www.amazon.com/dp/B0GJTFXNRX", "fake_token")

        assert price is None


# ---------------------------------------------------------------------------
# google_price_fetcher unit tests
# ---------------------------------------------------------------------------


def test_parse_price_from_text():
    from tools.google_price_fetcher import _parse_price_from_text
    assert _parse_price_from_text("799.00") == 799.00
    assert _parse_price_from_text("1,299.99") == 1299.99
    assert _parse_price_from_text("The price is $49.99 USD") == 49.99
    assert _parse_price_from_text("unavailable") is None
    assert _parse_price_from_text("") is None

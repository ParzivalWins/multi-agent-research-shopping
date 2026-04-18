import pytest
from unittest.mock import patch, MagicMock
from src.shopper import start_tracking, stop_tracking, check_prices

@patch("src.shopper.get_amazon_price")
@patch("src.shopper.add_tracked_product")
def test_start_tracking_success(mock_add, mock_get_price):
    mock_get_price.return_value = 19.99
    mock_add.return_value = True

    result = start_tracking("http://amazon.com/item", "C123")

    assert "Now tracking product" in result
    assert "$19.99" in result
    mock_add.assert_called_once_with("http://amazon.com/item", "C123", 19.99)

@patch("src.shopper.get_amazon_price")
def test_start_tracking_scrape_fail(mock_get_price):
    mock_get_price.return_value = None

    result = start_tracking("http://amazon.com/item", "C123")

    assert "Failed to retrieve the initial price" in result

@patch("src.shopper.remove_tracked_product")
def test_stop_tracking(mock_remove):
    mock_remove.return_value = True
    result = stop_tracking("http://amazon.com/item")
    assert "Successfully stopped tracking" in result

@patch("src.shopper.get_all_tracked_products")
@patch("src.shopper.get_amazon_price")
@patch("src.shopper.update_product_price")
def test_check_prices(mock_update, mock_get_price, mock_get_all):
    mock_get_all.return_value = {
        "http://amazon.com/item1": {"channel": "C1", "price": 20.00},
        "http://amazon.com/item2": {"channel": "C2", "price": 50.00},
        "http://amazon.com/item3": {"channel": "C3", "price": 10.00}
    }

    # Return different values for different calls
    # item1: drops to 15.00
    # item2: stays 50.00
    # item3: increases to 12.00
    mock_get_price.side_effect = [15.00, 50.00, 12.00]

    import json
    alerts_json = check_prices()
    alerts = json.loads(alerts_json)

    assert len(alerts) == 2

    assert alerts[0]["url"] == "http://amazon.com/item1"
    assert alerts[0]["channel"] == "C1"
    assert "dropped by $5.00" in alerts[0]["message"]

    assert alerts[1]["url"] == "http://amazon.com/item3"
    assert alerts[1]["channel"] == "C3"
    assert "increased by $2.00" in alerts[1]["message"]

    assert mock_update.call_count == 2
    mock_update.assert_any_call("http://amazon.com/item1", 15.00)
    mock_update.assert_any_call("http://amazon.com/item3", 12.00)

@patch("src.shopper.get_amazon_price")
@patch("src.shopper.add_tracked_product")
def test_start_tracking_add_fail(mock_add, mock_get_price):
    mock_get_price.return_value = 19.99
    mock_add.return_value = False

    result = start_tracking("http://amazon.com/item", "C123")

    assert "Failed to save tracking state" in result
    mock_add.assert_called_once_with("http://amazon.com/item", "C123", 19.99)

@patch("src.shopper.remove_tracked_product")
def test_stop_tracking_fail(mock_remove):
    mock_remove.return_value = False
    result = stop_tracking("http://amazon.com/item")
    assert "Failed to remove tracking" in result

@patch("src.shopper.get_all_tracked_products")
@patch("src.shopper.get_amazon_price")
@patch("src.shopper.update_product_price")
def test_check_prices_scrape_fail_skips(mock_update, mock_get_price, mock_get_all):
    mock_get_all.return_value = {
        "http://amazon.com/item1": {"channel": "C1", "price": 20.00},
    }

    # Return None for scrape fail
    mock_get_price.return_value = None

    import json
    alerts_json = check_prices()
    alerts = json.loads(alerts_json)

    assert len(alerts) == 0
    mock_update.assert_not_called()

import pytest
from unittest.mock import patch, MagicMock
from tools.gcs_helper import (
    add_tracked_product,
    remove_tracked_product,
    get_all_tracked_products,
    update_product_price,
    _ensure_bucket_exists
)

@patch("tools.gcs_helper._get_storage_client")
def test_add_tracked_product(mock_get_client):
    mock_client = MagicMock()
    mock_get_client.return_value = mock_client

    mock_bucket = MagicMock()
    mock_bucket.exists.return_value = True
    mock_client.bucket.return_value = mock_bucket

    mock_blob = MagicMock()
    mock_blob.exists.return_value = False # state file doesn't exist yet
    mock_bucket.blob.return_value = mock_blob

    result = add_tracked_product("http://test.com", "C123", 10.99)
    assert result is True
    mock_blob.upload_from_string.assert_called_once()
    args, kwargs = mock_blob.upload_from_string.call_args
    import json
    data = json.loads(args[0])
    assert "http://test.com" in data
    assert data["http://test.com"]["channel"] == "C123"
    assert data["http://test.com"]["price"] == 10.99

@patch("tools.gcs_helper._get_storage_client")
def test_remove_tracked_product(mock_get_client):
    mock_client = MagicMock()
    mock_get_client.return_value = mock_client

    mock_bucket = MagicMock()
    mock_bucket.exists.return_value = True
    mock_client.bucket.return_value = mock_bucket

    mock_blob = MagicMock()
    mock_blob.exists.return_value = True
    import json
    mock_blob.download_as_string.return_value = json.dumps({"http://test.com": {"channel": "C123", "price": 10.99}})
    mock_bucket.blob.return_value = mock_blob

    result = remove_tracked_product("http://test.com")
    assert result is True
    mock_blob.upload_from_string.assert_called_once()
    args, kwargs = mock_blob.upload_from_string.call_args
    data = json.loads(args[0])
    assert "http://test.com" not in data

@patch("tools.gcs_helper._get_storage_client")
def test_ensure_bucket_creates(mock_get_client):
    mock_client = MagicMock()
    mock_bucket = MagicMock()
    mock_bucket.exists.return_value = False
    mock_client.bucket.return_value = mock_bucket

    _ensure_bucket_exists(mock_client)
    mock_bucket.create.assert_called_once_with(location="us-central1")

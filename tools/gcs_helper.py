import os
import json
import logging
from typing import Dict, Any, Optional

from google.cloud import storage
from google.cloud.exceptions import NotFound

logger = logging.getLogger(__name__)

BUCKET_NAME = os.environ.get("SHOPPER_STATE_BUCKET", "geminislackmulltiagentshop-shopper-state")
STATE_FILE = "shopper_state.json"

def _get_storage_client() -> Optional[storage.Client]:
    try:
        return storage.Client()
    except Exception as e:
        logger.error(f"Failed to initialize GCP storage client: {e}")
        return None

def _ensure_bucket_exists(client: storage.Client) -> Optional[storage.Bucket]:
    try:
        bucket = client.bucket(BUCKET_NAME)
        if not bucket.exists():
            logger.info(f"Bucket {BUCKET_NAME} does not exist. Creating it...")
            # We must specify a location or let it use the default.
            bucket.create(location="us-central1")
        return bucket
    except Exception as e:
        logger.error(f"Failed to ensure bucket exists: {e}")
        return None

def _read_state() -> Dict[str, Any]:
    client = _get_storage_client()
    if not client:
        return {}

    bucket = _ensure_bucket_exists(client)
    if not bucket:
        return {}

    blob = bucket.blob(STATE_FILE)
    try:
        if blob.exists():
            content = blob.download_as_string()
            return json.loads(content)
        else:
            return {}
    except Exception as e:
        logger.error(f"Failed to read state from GCS: {e}")
        return {}

def _write_state(state: Dict[str, Any]) -> bool:
    client = _get_storage_client()
    if not client:
        return False

    bucket = _ensure_bucket_exists(client)
    if not bucket:
        return False

    blob = bucket.blob(STATE_FILE)
    try:
        blob.upload_from_string(json.dumps(state, indent=2), content_type="application/json")
        return True
    except Exception as e:
        logger.error(f"Failed to write state to GCS: {e}")
        return False

def add_tracked_product(url: str, channel: str, initial_price: float) -> bool:
    state = _read_state()
    state[url] = {
        "channel": channel,
        "price": initial_price
    }
    return _write_state(state)

def remove_tracked_product(url: str) -> bool:
    state = _read_state()
    if url in state:
        del state[url]
        return _write_state(state)
    return True # Already removed

def get_all_tracked_products() -> Dict[str, Any]:
    return _read_state()

def update_product_price(url: str, new_price: float) -> bool:
    state = _read_state()
    if url in state:
        state[url]["price"] = new_price
        return _write_state(state)
    return False

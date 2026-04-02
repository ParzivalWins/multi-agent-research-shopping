import os
import logging
from typing import Optional

from apify_client import ApifyClient

logger = logging.getLogger(__name__)

def get_amazon_price(url: str, apify_token: Optional[str] = None) -> Optional[float]:
    """
    Scrapes the Amazon product URL to find the current price using Apify.
    Returns the price as a float, or None if it fails.
    """
    token = apify_token or os.environ.get("APIFY_PAT")
    if not token:
        logger.error("SCRAPE_FAILURE: Missing APIFY_PAT")
        return None

    try:
        client = ApifyClient(token)

        # We use scraply/amazon-product-scraper as identified in the prompt
        run_input = {
            "startUrls": [{"url": url}],
            "currency": "USD",
            "country": "US",
            "proxyConfig": {"useApifyProxy": True},
            "maxItems": 1
        }

        # Run the actor and wait for it to finish
        run = client.actor("scraply/amazon-product-scraper").call(run_input=run_input)

        if run is None or run.get("defaultDatasetId") is None:
             logger.error("SCRAPE_FAILURE: Could not retrieve dataset ID from Apify run.")
             return None

        # Fetch results from the run's dataset
        dataset_items = client.dataset(run["defaultDatasetId"]).list_items().items

        if not dataset_items:
            logger.error("SCRAPE_FAILURE: No items found in the Apify dataset.")
            return None

        item = dataset_items[0]

        # scraply returns prices in various ways, usually price, price_string, etc.
        price = item.get("price")

        if price is None:
            logger.error(f"SCRAPE_FAILURE: Price not found in dataset item. Item keys: {list(item.keys())}")
            return None

        return float(price)

    except Exception as e:
        logger.error(f"SCRAPE_FAILURE: Site Structure Changes or Apify Error. {str(e)}")
        return None

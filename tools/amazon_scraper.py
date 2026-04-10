import os
import re
import logging
from typing import Optional

from apify_client import ApifyClient

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# URL helpers
# ---------------------------------------------------------------------------

_ASIN_RE = re.compile(r"/(?:dp|gp/product)/([A-Z0-9]{10})")


def _normalize_amazon_url(url: str) -> str:
    """Strip query params & SEO slugs, return canonical /dp/ASIN URL."""
    m = _ASIN_RE.search(url)
    if m:
        return f"https://www.amazon.com/dp/{m.group(1)}"
    return url  # fallback: return as-is


def _extract_price(item: dict) -> Optional[float]:
    """Try several known keys to pull a numeric price from Apify output."""
    for key in ("price", "sale_price", "current_price", "price_raw"):
        val = item.get(key)
        if val is not None:
            try:
                return float(val)
            except (TypeError, ValueError):
                continue

    # Some actors return a formatted string like "$699.99"
    price_str = item.get("price_string") or item.get("priceString") or ""
    cleaned = re.sub(r"[^\d.]", "", str(price_str))
    if cleaned:
        try:
            return float(cleaned)
        except ValueError:
            pass

    return None


# ---------------------------------------------------------------------------
# Scraper runners
# ---------------------------------------------------------------------------

def _run_scraply(client: ApifyClient, url: str) -> Optional[float]:
    """Primary actor: scraply/amazon-product-scraper."""
    try:
        run = client.actor("scraply/amazon-product-scraper").call(run_input={
            "startUrls": [{"url": url}],
            "currency": "USD",
            "country": "US",
            "proxyConfig": {"useApifyProxy": True},
            "maxItems": 1,
        })
        if not run or not run.get("defaultDatasetId"):
            return None
        items = client.dataset(run["defaultDatasetId"]).list_items().items
        if not items:
            return None
        return _extract_price(items[0])
    except Exception as e:
        logger.warning(f"scraply actor failed: {e}")
        return None


def _run_junglee(client: ApifyClient, url: str) -> Optional[float]:
    """Fallback actor: junglee/amazon-crawler."""
    try:
        run = client.actor("junglee/amazon-crawler").call(run_input={
            "startUrls": [{"url": url}],
            "proxyConfiguration": {"useApifyProxy": True},
            "maxItems": 1,
        })
        if not run or not run.get("defaultDatasetId"):
            return None
        items = client.dataset(run["defaultDatasetId"]).list_items().items
        if not items:
            return None
        return _extract_price(items[0])
    except Exception as e:
        logger.warning(f"junglee actor failed: {e}")
        return None


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def get_amazon_price(url: str, apify_token: Optional[str] = None) -> Optional[float]:
    """
    Scrapes the Amazon product URL to find the current price using Apify.
    Returns the price as a float, or None if it fails.

    Strategy:
      1.  Try primary actor with the original URL.
      2.  If that fails and the URL has SEO slugs, retry with the
          canonical /dp/ASIN URL.
      3.  If still failing, fall back to the junglee/amazon-crawler actor.
    """
    token = apify_token or os.environ.get("APIFY_PAT")
    if not token:
        logger.error("SCRAPE_FAILURE: Missing APIFY_PAT")
        return None

    client = ApifyClient(token)
    canonical = _normalize_amazon_url(url)

    # --- Attempt 1: primary actor, original URL ---
    price = _run_scraply(client, url)
    if price is not None:
        return price

    # --- Attempt 2: primary actor, canonical URL (if different) ---
    if canonical != url:
        logger.info(f"Retrying scraply with canonical URL: {canonical}")
        price = _run_scraply(client, canonical)
        if price is not None:
            return price

    # --- Attempt 3: fallback actor ---
    logger.info("Primary actor failed. Falling back to junglee/amazon-crawler")
    price = _run_junglee(client, canonical)
    if price is not None:
        return price

    logger.error(f"SCRAPE_FAILURE: All actors failed for {url}")
    return None

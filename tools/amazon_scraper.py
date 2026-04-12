"""
Amazon Price Scraper — v1.1

Multi-backend price extraction with waterfall strategy:
  1. Gemini Search Grounding (free, no scraping)
  2. Apify primary actor (pay-per-use, $5/mo free credits)
  3. Apify fallback actor (pay-per-use)

Backend controlled by PRICE_BACKEND env var:
  - "grounding" (default): Gemini Search Grounding → Apify fallback
  - "apify":               Apify-only (skip grounding)
"""

import os
import re
import logging
from typing import Optional

from apify_client import ApifyClient

from tools.google_price_fetcher import get_price_via_grounding

logger = logging.getLogger(__name__)

PRICE_BACKEND = os.environ.get("PRICE_BACKEND", "grounding")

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
# Apify actor runners (pay-per-use, no rental required)
# ---------------------------------------------------------------------------

def _run_apify_primary(client: ApifyClient, url: str) -> Optional[float]:
    """Primary actor: junglee/amazon-crawler (Amazon product scraper, pay-per-use)."""
    try:
        run = client.actor("junglee/amazon-crawler").call(run_input={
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
        logger.warning(f"apify primary actor failed: {e}")
        return None


def _run_apify_fallback(client: ApifyClient, url: str) -> Optional[float]:
    """Fallback actor: apify/e-commerce-scraping-tool (first-party, PPE)."""
    try:
        run = client.actor("apify/e-commerce-scraping-tool").call(run_input={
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
        logger.warning(f"apify fallback actor failed: {e}")
        return None


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def get_amazon_price(url: str, apify_token: Optional[str] = None) -> Optional[float]:
    """
    Fetches the current Amazon product price using a waterfall strategy.

    When PRICE_BACKEND="grounding" (default):
      1.  Gemini Search Grounding (free, no scraping)
      2.  Apify primary actor, original URL
      3.  Apify primary actor, canonical /dp/ASIN URL (if different)
      4.  Apify fallback actor

    When PRICE_BACKEND="apify":
      Skips grounding, uses Apify actors only (steps 2-4 above).
    """
    canonical = _normalize_amazon_url(url)

    # --- Tier 1: Gemini Search Grounding ---
    if PRICE_BACKEND == "grounding":
        price = get_price_via_grounding(canonical)
        if price is not None:
            return price
        logger.info("Grounding did not return a price. Falling back to Apify.")

    # --- Tier 2+: Apify actors ---
    token = apify_token or os.environ.get("APIFY_PAT")
    if not token:
        logger.error("SCRAPE_FAILURE: Missing APIFY_PAT and grounding failed")
        return None

    client = ApifyClient(token)

    # Attempt: primary actor, original URL
    price = _run_apify_primary(client, url)
    if price is not None:
        return price

    # Attempt: primary actor, canonical URL (if different)
    if canonical != url:
        logger.info(f"Retrying apify primary with canonical URL: {canonical}")
        price = _run_apify_primary(client, canonical)
        if price is not None:
            return price

    # Attempt: fallback actor
    logger.info("Primary actor failed. Falling back to apify/e-commerce-scraping-tool")
    price = _run_apify_fallback(client, canonical)
    if price is not None:
        return price

    logger.error(f"SCRAPE_FAILURE: All backends failed for {url}")
    return None

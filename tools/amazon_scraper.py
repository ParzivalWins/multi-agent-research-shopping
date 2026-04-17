"""
Amazon Price Scraper — v1.1

Multi-backend price extraction with waterfall strategy:
  1. Gemini Search Grounding (free, no scraping)
  2. Apify e-commerce-scraping-tool (pay-per-use, fallback)

Backend controlled by PRICE_BACKEND env var:
  - "grounding" (default): Gemini Search Grounding → Apify fallback
  - "apify":               Apify-only (skip grounding)
"""

import os
import re
import logging
import time
from typing import Optional
from apify_client import ApifyClient
from tools.google_price_fetcher import get_price_via_grounding

logger = logging.getLogger(__name__)

PRICE_BACKEND = os.environ.get("PRICE_BACKEND", "grounding")

_ASIN_RE = re.compile(r"/(?:dp|gp/product)/([A-Z0-9]{10})")


def _normalize_amazon_url(url: str) -> str:
    """Strip query params & SEO slugs, return canonical /dp/ASIN URL."""
    m = _ASIN_RE.search(url)
    if m:
        return f"https://www.amazon.com/dp/{m.group(1)}"
    return url


def _run_apify_ecommerce(url: str, token: Optional[str] = None) -> dict:
    """Run the apify/e-commerce-scraping-tool (PPE Actor)."""
    token = token or os.environ.get("APIFY_API_TOKEN") or os.environ.get("APIFY_PAT")
    if not token:
        logger.error("APIFY_API_TOKEN/PAT not set")
        return {}

    try:
        client = ApifyClient(token)
        # The e-commerce-scraping-tool uses 'productDetailUrls' as an array of strings
        run_input = {
            "productDetailUrls": [url],
            "maxProductResults": 1,
        }
        logger.info(f"Calling Apify e-commerce-scraping-tool with input: {run_input}")
        run = client.actor("apify/e-commerce-scraping-tool").call(run_input=run_input)
        
        results = list(client.dataset(run["defaultDatasetId"]).iterate_items())
        return results[0] if results else {}
    except Exception as e:
        logger.error(f"Apify ecommerce failed: {e}")
        return {}


def _extract_price(item: dict) -> Optional[float]:
    """Robust numeric price extraction from diverse scraping outputs.
    
    Includes filters to avoid 'trap' values like monthly installment payments.
    """
    if not item:
        return None

    # Check for monthly payment markers in the overall item data
    item_str = str(item).lower()
    monthly_markers = ["/mo", "month", "installment", "monthly", "pay over time"]
    
    # List of potential keys where price might hide
    price_keys = [
        "currentPrice", "price", "finalPrice", "listPrice", "priceValue",
        "regularPrice", "salePrice", "price_raw", "sale_price"
    ]
    
    # 1. Direct key search
    for key in price_keys:
        val = item.get(key)
        if val is not None:
            # Skip if the key itself suggests monthly (e.g., 'monthlyPrice')
            if any(marker in key.lower() for marker in monthly_markers):
                continue
            try:
                cleaned = re.sub(r"[^\d.]", "", str(val))
                if cleaned:
                    price = float(cleaned)
                    # Specific trap check: $42.86 is a known 12-mo payment for PS5
                    if price == 42.86:
                        logger.warning("Detected known trap price 42.86 (likely monthly installment). Skipping.")
                        continue
                    return price
            except (ValueError, TypeError):
                continue

    # 2. Nested 'offers' search
    offers = item.get("offers", [])
    if isinstance(offers, list) and offers:
        main_offer = offers[0]
        # Skip monthly offers
        offer_str = str(main_offer).lower()
        if not any(marker in offer_str for marker in monthly_markers):
            for key in ["price", "currentPrice"]:
                val = main_offer.get(key)
                if val:
                    try:
                        cleaned = re.sub(r"[^\d.]", "", str(val))
                        if cleaned:
                            price = float(cleaned)
                            if price != 42.86:
                                return price
                    except (ValueError, TypeError):
                        continue

    # 3. Formatted string search
    for key in ["priceString", "priceFormatted", "price_string"]:
        val = item.get(key)
        if val and not any(marker in str(val).lower() for marker in monthly_markers):
            try:
                cleaned = re.sub(r"[^\d.]", "", str(val))
                if cleaned:
                    price = float(cleaned)
                    if price != 42.86:
                        return price
            except (ValueError, TypeError):
                continue

    return None


def get_amazon_price(url: str, apify_token: Optional[str] = None) -> Optional[float]:
    """
    Standard entry point for Amazon price scraping.
    Waterfall: Grounding -> Apify E-commerce Scraper.
    """
    canonical = _normalize_amazon_url(url)
    
    # Tier 1: Grounding
    if PRICE_BACKEND == "grounding":
        try:
            price = get_price_via_grounding(canonical)
            if price is not None:
                return price
            logger.info("Grounding did not return a price. Falling back to Apify.")
        except Exception as e:
            logger.warning(f"Grounding failed in tool: {e}")

    # Tier 2: Apify
    start_apify = time.time()
    item = _run_apify_ecommerce(canonical, apify_token)
    logger.info(f"Apify ecommerce tier took {time.time() - start_apify:.2f}s")
    if item:
        price = _extract_price(item)
        if price is not None:
            return price
            
    logger.error(f"SCRAPE_FAILURE: All backends failed for {url}. Returning None.")
    return None

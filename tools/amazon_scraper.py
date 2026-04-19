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


def _run_apify_amazon(url: str, token: Optional[str] = None) -> dict:
    """Run Amazon-specific Apify actor, with generic actor as sub-fallback.
    
    Strategy:
      1. apify/amazon-product-scraper (ASIN-based, handles bot-detection)
      2. apify/e-commerce-scraping-tool (URL-based, for new/unlisted ASINs)
    """
    token = token or os.environ.get("APIFY_API_TOKEN") or os.environ.get("APIFY_PAT")
    if not token:
        logger.error("APIFY_API_TOKEN/PAT not set")
        return {}

    asin_match = _ASIN_RE.search(url)
    asin = asin_match.group(1) if asin_match else None

    try:
        client = ApifyClient(token)
    except Exception as e:
        logger.error(f"Apify client init failed: {e}")
        return {}

    # Layer 1: Amazon-specific actor (best quality, ASIN-based)
    if asin:
        try:
            run_input = {"asinList": [asin], "maxItems": 1}
            logger.info(f"Calling Apify amazon-product-scraper for ASIN {asin}")
            run = client.actor("apify/amazon-product-scraper").call(run_input=run_input)
            results = list(client.dataset(run["defaultDatasetId"]).iterate_items())
            if results:
                logger.info(f"Apify amazon-product-scraper returned keys: {list(results[0].keys())}")
                return results[0]
            logger.warning(f"Apify amazon-product-scraper returned empty for ASIN {asin}. Falling back to generic actor.")
        except Exception as e:
            logger.warning(f"Apify amazon-product-scraper failed for ASIN {asin}: {e}. Falling back to generic actor.")

    # Layer 2: Generic e-commerce actor (URL-based, catches new/unlisted ASINs)
    try:
        run_input = {"detailsUrls": [{"url": url}], "maxProductResults": 1}
        logger.info(f"Calling Apify e-commerce-scraping-tool for {url}")
        run = client.actor("apify/e-commerce-scraping-tool").call(run_input=run_input)
        results = list(client.dataset(run["defaultDatasetId"]).iterate_items())
        if results:
            logger.info(f"Apify e-commerce-scraping-tool returned keys: {list(results[0].keys())}")
            return results[0]
    except Exception as e:
        logger.error(f"Apify e-commerce-scraping-tool failed for {url}: {e}")

    return {}


def _extract_price(item: dict, hint_price: Optional[float] = None) -> Optional[float]:
    """Robust numeric price extraction from diverse scraping outputs.
    
    Includes filters to avoid 'trap' values like monthly installment payments
    and performs a sanity check against hint_price if provided.
    """
    if not item:
        return None

    def is_reasonable(p: float) -> bool:
        if hint_price is None:
            return True
        # Reject if price deviates by more than 50% from the hint
        # This catches $27.00 for a $500 Mac Mini.
        lower_bound = hint_price * 0.5
        upper_bound = hint_price * 2.0
        if not (lower_bound <= p <= upper_bound):
            logger.warning(f"Rejecting unreasonable price ${p:.2f} (Hint: ${hint_price:.2f})")
            return False
        return True

    # Check for monthly payment markers in the overall item data
    item_str = str(item).lower()
    monthly_markers = ["/mo", "month", "installment", "monthly", "pay over time"]
    
    # List of potential keys where price might hide (ordered by likelihood)
    price_keys = [
        "currentPrice", "price", "finalPrice", "sellingPrice", "priceValue",
        "regularPrice", "salePrice", "price_raw", "sale_price", "listPrice"
    ]
    
    # 1. Direct key search
    for key in price_keys:
        try:
            val = item.get(key)
            if val is not None:
                price = float(re.sub(r"[^\d.]", "", str(val)))
                return price
        except (ValueError, TypeError):
            continue

    # 2. Nested 'offers' or 'pricing' — handles BOTH dict and list formats
    for container_key in ["offers", "pricing"]:
        container = item.get(container_key)
        if not container:
            continue
        # Normalize: wrap a plain dict into a list for uniform handling
        entries = [container] if isinstance(container, dict) else container
        if not isinstance(entries, list):
            continue
        for entry in entries[:3]:
            entry_str = str(entry).lower()
            if any(marker in entry_str for marker in monthly_markers):
                continue
            for key in ["price", "currentPrice", "value", "lowPrice"]:
                val = entry.get(key)
                if val is not None and str(val).strip() not in ("", "None", "null"):
                    try:
                        cleaned = re.sub(r"[^\d.]", "", str(val))
                        if cleaned:
                            price = float(cleaned)
                            if price > 0:
                                return price
                    except (ValueError, TypeError):
                        continue

    # 3. Formatted string search
    for key in ["priceString", "priceFormatted", "price_string", "formattedPrice"]:
        val = item.get(key)
        if val and not any(marker in str(val).lower() for marker in monthly_markers):
            try:
                cleaned = re.sub(r"[^\d.]", "", str(val))
                if cleaned:
                    price = float(cleaned)
                    return price
            except (ValueError, TypeError):
                continue

    # 4. Wide sweep: any key containing the word 'price'
    for key, val in item.items():
        if "price" in key.lower() and val:
            # Skip keys that hint at monthly/installment plans
            if any(m in key.lower() for m in ["monthly", "installment", "financing"]):
                continue
            try:
                cleaned = re.sub(r"[^\d.]", "", str(val))
                if cleaned:
                    price = float(cleaned)
                    if price > 0:
                        logger.info(f"Wide-sweep found price ${price:.2f} in key '{key}'")
                        return price
            except (ValueError, TypeError):
                continue

    logger.warning(f"Price extraction failed. Available keys: {list(item.keys())}")
    logger.warning(f"Apify price-related keys: { {k: v for k, v in item.items() if any(x in k.lower() for x in ['price', 'cost', 'amount', 'value', 'offer'])} }")
    return None


def get_amazon_price(url: str, apify_token: Optional[str] = None, hint_price: Optional[float] = None) -> Optional[float]:
    """
    Standard entry point for Amazon price scraping.
    Waterfall: Grounding -> Apify E-commerce Scraper.
    
    This function enforces a Global Sanity Gate: No price is returned 
    unless it passes validation against the hint_price.
    """
    canonical = _normalize_amazon_url(url)
    
    def validate(p: float) -> bool:
        if p <= 0: return False
        
        # 1. Category-based flooring (Earbuds/Phones shouldn't be $12.00)
        url_lower = url.lower()
        if any(kw in url_lower for kw in ["buds", "ear", "headphone", "phone"]):
            if p < 20.0:
                logger.warning(f"Rejecting category outlier: ${p:.2f} seems too low for audio/phone hardware.")
                return False
        
        # 2. Hint-based sanity check
        if hint_price is not None:
            lower_bound = hint_price * 0.5
            upper_bound = hint_price * 2.5 # Give some room for deals/markups
            if not (lower_bound <= p <= upper_bound):
                logger.error(f"VERIFICATION FAILURE: Price ${p:.2f} deviates too far from hint ${hint_price:.2f}. Rejecting.")
                return False
        
        return True

    # Tier 1: Grounding
    if PRICE_BACKEND == "grounding":
        try:
            # Preserve the original Amazon slug for grounding when available.
            # Canonical /dp/ URLs are still used for scraper fallbacks.
            grounding_url = url if "/dp/" in url and canonical != url else canonical
            p = get_price_via_grounding(grounding_url, hint_price=hint_price)
            if p is not None and validate(p):
                return p
        except Exception as e:
            logger.warning(f"Grounding tier failed: {e}")

    # Tier 2: Apify Amazon Scraper Fallback
    start_apify = time.time()
    item = _run_apify_amazon(canonical, apify_token)
    logger.info(f"Apify amazon scraper tier took {time.time() - start_apify:.2f}s")
    if item:
        p = _extract_price(item, hint_price=hint_price)
        if p is not None and validate(p):
            return p
            
    logger.error(f"SCRAPE_FAILURE: All backends failed for {url}. Returning None.")
    return None

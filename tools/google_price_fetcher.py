"""
Google Price Fetcher — v1.1

Uses Gemini Search Grounding (backed by Google's Shopping Graph)
to extract current Amazon product prices without scraping.

Cost: FREE — 1,500 grounded prompts/day included with Vertex AI.
Overage: $35/1,000 prompts (unlikely to hit for our use case).
"""

import os
import re
import logging
import time
from typing import Optional

from google import genai
from google.genai import types

logger = logging.getLogger(__name__)

_PRICE_RE = re.compile(r"\d[\d,]*\.\d{2}")
_PRICE_LOOSE_RE = re.compile(r"\$?([\d,]+\.\d{2})")


def _parse_price_from_text(text: str) -> Optional[float]:
    """Extract the current/final purchase price from model response text.
    
    Strategy:
      1. Anchored pattern: Look for a price immediately following context keywords.
      2. Exclude results that check for installment plan keywords.
    """
    if "PRICE_NOT_FOUND" in text:
        return None

    # Anchored patterns: price that immediately follows context keywords
    _CURRENT_PRICE_RE = re.compile(
        r"(?:total(?:ly)?|final(?:ly)?|full|now|today|listed?\s+(?:at|for)|available\s+(?:at|for))"
        r"[^\d$]*\$?([\d,]+\.?\d{0,2})",
        re.IGNORECASE,
    )
    m = _CURRENT_PRICE_RE.search(text)
    if m:
        matched_start = m.start(1)
        prefix = text[max(0, matched_start-30):matched_start].lower()
        if not any(x in prefix for x in ["/mo", "month", "installment", "pay"]):
            try:
                price_str = m.group(1).replace(",", "")
                price = float(price_str)
                # Filter out generic 'hallucination' numbers that look like dates or small weights
                if price > 2.0:
                    return price
            except ValueError:
                pass

    # Fallback to general price-like pattern only if it definitely looks like a price ($100.00)
    matches = _PRICE_RE.findall(text)
    for match in matches:
        try:
            price = float(match.replace(",", ""))
            if price > 2.0:
                return price
        except ValueError:
            continue
    return None


def get_price_via_grounding(url: str, hint_price: Optional[float] = None) -> Optional[float]:
    """
    Use Gemini 2.5 Flash + Google Search Grounding to fetch the current
    price of an Amazon product.

    This queries Google's Shopping Graph via Search Grounding, which indexes
    Amazon pricing. No scraping, no proxies, fully TOS-compliant.

    Args:
        url: An Amazon product URL (any format — full, canonical, etc.)

    Returns:
        The product price as a float, or None if the price could not be determined.
    """
    try:
        client = genai.Client(vertexai=True, project=os.environ.get(
            "GOOGLE_CLOUD_PROJECT", "geminislackmulltiagentshop"),
            location=os.environ.get("GOOGLE_CLOUD_LOCATION", "us-central1"),
        )

        # Extract ASIN for a more targeted search query
        asin_match = re.search(r"/(?:dp|gp/product)/([A-Z0-9]{10})", url)
        asin = asin_match.group(1) if asin_match else None

        # Use a conversational prompt — "reply with only X" causes empty responses
        # when the model cites grounding results inline instead of quoting prices.
        hint_str = f" The price is expected to be around ${hint_price:.2f}" if hint_price else ""
        if asin:
            prompt = (
                f"Search Google Shopping for Amazon ASIN {asin}.{hint_str} "
                f"State the current TOTAL purchase price on Amazon as a dollar amount (e.g. $499.99). "
                f"MANDATORY: Ignore all monthly installment or financing quotes. "
                f"State ONLY the full one-time purchase price as a single dollar amount. "
                f"If you cannot find the price, reply exactly with: PRICE_NOT_FOUND"
            )
        else:
            prompt = (
                f"Find the current full purchase price for the product at {url}.{hint_str} "
                f"Format it as a dollar amount (e.g. $499.99). Exclude monthly payment options. "
                f"If you cannot find the price, reply exactly with: PRICE_NOT_FOUND"
            )

        start_time = time.time()
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt,
            config=types.GenerateContentConfig(
                tools=[{"google_search": {}}],
            ),
        )
        logger.info(f"Grounding API call took {time.time() - start_time:.2f}s")

        # Primary: parse the model's text response
        raw_text = (response.text or "").strip()
        logger.info(f"Grounding response for {url}: {raw_text!r}")
        price = _parse_price_from_text(raw_text)
        if price is not None:
            logger.info(f"Grounding extracted price ${price:.2f} from text for {url}")
            return price

        logger.warning(f"Grounding returned no parseable price for {url}. Raw: {raw_text!r}")
        return None

    except Exception as e:
        logger.warning(f"Google Search Grounding failed: {e}")
        return None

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
from typing import Optional

from google import genai
from google.genai import types

logger = logging.getLogger(__name__)

_PRICE_RE = re.compile(r"\d[\d,]*\.\d{2}")


def _parse_price_from_text(text: str) -> Optional[float]:
    """Extract the first dollar-style numeric price from model output."""
    # Remove commas and find price patterns like 799.00 or 1,299.99
    matches = _PRICE_RE.findall(text)
    if matches:
        try:
            return float(matches[0].replace(",", ""))
        except ValueError:
            pass
    return None


def get_price_via_grounding(url: str) -> Optional[float]:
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
        if asin_match:
            asin = asin_match.group(1)
            prompt = (
                f"Search Google Shopping for the Amazon product with ASIN {asin} "
                f"(URL: {url}). "
                "What is the exact current selling price in USD on Amazon.com? "
                "Reply with ONLY the numeric dollar amount (e.g. 799.00). "
                "No dollar sign, no text, just the number."
            )
        else:
            prompt = (
                f"What is the exact current selling price in USD for the Amazon product "
                f"at this URL: {url} ? "
                "Reply with ONLY the numeric dollar price (e.g. 799.00). "
                "Do not include a dollar sign, currency label, or any other text."
            )

        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt,
            config=types.GenerateContentConfig(
                tools=[{"google_search": {}}],
            ),
        )

        raw_text = response.text.strip()
        logger.info(f"Grounding response for {url}: {raw_text}")

        price = _parse_price_from_text(raw_text)
        if price is not None:
            logger.info(f"Grounding extracted price ${price:.2f} for {url}")
            return price

        logger.warning(f"Grounding returned non-numeric response: {raw_text}")
        return None

    except Exception as e:
        logger.warning(f"Google Search Grounding failed: {e}")
        return None

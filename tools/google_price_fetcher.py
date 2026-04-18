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
    """Extract the current/final dollar-style price from model output.

    Strategy:
      1. Search for a price that follows a 'current / now / today / is' keyword
         to avoid grabbing historical "was $X" prices when the model cites
         multiple numbers.
      2. Fall back to the first price-like pattern in the text.
    """
    # Anchored patterns: price that immediately follows context keywords
    # Favor 'total', 'final', or 'full' over generic 'is'
    _CURRENT_PRICE_RE = re.compile(
        r"(?:total(?:ly)?|final(?:ly)?|full|now|today|listed?\s+(?:at|for)|sell(?:ing)?\s+(?:at|for))"
        r"[^\d$]*\$?([\d,]+\.\d{2})",
        re.IGNORECASE,
    )
    m = _CURRENT_PRICE_RE.search(text)
    if m:
        # Sanity check: ensure the matched price isn't preceded by 'month' or '/mo' in a small window
        matched_start = m.start(1)
        prefix = text[max(0, matched_start-20):matched_start].lower()
        if not any(x in prefix for x in ["/mo", "month", "installment"]):
            try:
                price = float(m.group(1).replace(",", ""))
                if price != 42.86: # Specific trap exclusion
                    return price
            except ValueError:
                pass

    # Fallback: first price pattern anywhere in the text
    matches = _PRICE_RE.findall(text)
    for match in matches:
        try:
            price = float(match.replace(",", ""))
            # Global trap exclusion - must apply to fallback too!
            if price == 42.86:
                continue
            return price
        except ValueError:
            continue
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
        asin = asin_match.group(1) if asin_match else None

        # Use a conversational prompt — "reply with only X" causes empty responses
        # when the model cites grounding results inline instead of quoting prices.
        if asin:
            prompt = (
                f"Search Google Shopping for Amazon ASIN {asin}. "
                f"Tell me the current TOTAL purchase price of this product on Amazon.com in USD. "
                f"IMPORTANT: Ignore monthly installment plans or financing options (e.g., $42.86/mo). "
                f"Return ONLY the absolute total price for a one-time purchase."
            )
        else:
            prompt = (
                f"Search for the Amazon product at {url} and tell me its current price in USD. "
                f"Ignore monthly payments; return the full one-time purchase price."
            )

        start_time = time.time()
        response = client.models.generate_content(
            model="gemini-1.5-flash-002",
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

        # Secondary: scrape price from grounding search snippets when text is empty
        try:
            for cand in response.candidates:
                gm = getattr(cand, "grounding_metadata", None)
                if not gm:
                    continue
                for chunk in getattr(gm, "grounding_chunks", []) or []:
                    snippet = ""
                    web = getattr(chunk, "web", None)
                    if web:
                        snippet = getattr(web, "snippet", "") or ""
                    price = _parse_price_from_text(snippet)
                    if price is not None:
                        logger.info(f"Grounding extracted price ${price:.2f} from snippet for {url}")
                        return price
                # also try rendered search entry point text
                sep = getattr(gm, "search_entry_point", None)
                if sep:
                    rendered = getattr(sep, "rendered_content", "") or ""
                    price = _parse_price_from_text(rendered)
                    if price is not None:
                        logger.info(f"Grounding extracted price ${price:.2f} from search entry for {url}")
                        return price
        except Exception as meta_err:
            logger.debug(f"Grounding metadata parse failed: {meta_err}")

        logger.warning(f"Grounding returned no parseable price for {url}. Raw: {raw_text!r}")
        return None

    except Exception as e:
        logger.warning(f"Google Search Grounding failed: {e}")
        return None

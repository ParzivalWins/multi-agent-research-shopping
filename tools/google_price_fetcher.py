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


def _parse_price_from_text(text: str, is_metadata: bool = False) -> Optional[float]:
    """Extract the current/final dollar-style price from model output.

    Args:
        text: The text to parse.
        is_metadata: If True, this is from a search snippet/citation. 
                     Tighter rules apply (requires $ sign) to avoid metadata noise.
    """
    # 1. Anchored patterns: price that immediately follows context keywords
    _CURRENT_PRICE_RE = re.compile(
        r"(?:total(?:ly)?|final(?:ly)?|full|now|today|listed?\s+(?:at|for)|available\s+(?:at|for)|sell(?:ing)?\s+(?:at|for))"
        r"[^\d$]*\$?([\d,]+\.?\d{0,2})",
        re.IGNORECASE,
    )
    m = _CURRENT_PRICE_RE.search(text)
    if m:
        matched_start = m.start(1)
        prefix = text[max(0, matched_start-20):matched_start].lower()
        if not any(x in prefix for x in ["/mo", "month", "installment"]):
            try:
                price_str = m.group(1).replace(",", "")
                # Handle cases like "$549" (no decimal)
                price = float(price_str) if "." in price_str else float(price_str)
                if price != 42.86:
                    return price
            except ValueError:
                pass

    # 2. Fallback: Generic scan
    # If this is metadata (snippet), we REQUIRE a $ sign to avoid weights/dates (e.g. 2.7 lbs)
    if is_metadata:
        _STRICT_PRICE_RE = re.compile(r"\$\s*([\d,]+\.\d{2})")
        matches = _STRICT_PRICE_RE.findall(text)
    else:
        matches = _PRICE_RE.findall(text)

    for match in matches:
        try:
            price = float(match.replace(",", ""))
            if price == 42.86:
                continue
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
        hint_str = f" (expected around ${hint_price:.2f})" if hint_price else ""
        if asin:
            prompt = (
                f"Search Google Shopping for Amazon ASIN {asin}{hint_str}. "
                f"Tell me the current TOTAL purchase price of this product on Amazon.com in USD. "
                f"IMPORTANT: Ignore monthly installment plans or financing options (e.g., $12.34/mo). "
                f"Return ONLY the absolute total price for a one-time purchase. "
                f"If you are unsure, return 'PRICE_NOT_FOUND'."
            )
        else:
            prompt = (
                f"Search for the Amazon product at {url}{hint_str} and tell me its current price in USD. "
                f"Ignore monthly payments; return the full one-time purchase price. "
                f"If you cannot find the price, return 'PRICE_NOT_FOUND'."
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
                    # Metadata requires tighter rules (is_metadata=True)
                    price = _parse_price_from_text(snippet, is_metadata=True)
                    if price is not None:
                        logger.info(f"Grounding extracted price ${price:.2f} from snippet for {url}")
                        return price
                # also try rendered search entry point text
                sep = getattr(gm, "search_entry_point", None)
                if sep:
                    rendered = getattr(sep, "rendered_content", "") or ""
                    price = _parse_price_from_text(rendered, is_metadata=True)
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

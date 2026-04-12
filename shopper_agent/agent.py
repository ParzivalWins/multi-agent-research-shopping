import json
import os
import re
import logging
from typing import Optional, Dict, Any
from google.adk import Agent
from google.adk.apps import App
from google.adk.apps.app import ContextCacheConfig
from apify_client import ApifyClient
from google.cloud import storage
from src.settings import settings

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

MOCK_MODE = settings.MOCK_MODE
BUCKET_NAME = settings.SHOPPER_STATE_BUCKET
STATE_FILE = "shopper_state.json"
PRICE_BACKEND = os.environ.get("PRICE_BACKEND", "grounding")

_ASIN_RE = re.compile(r"/(?:dp|gp/product)/([A-Z0-9]{10})")


def _normalize_amazon_url(url: str) -> str:
    """Strip query params & SEO slugs, return canonical /dp/ASIN URL."""
    m = _ASIN_RE.search(url)
    if m:
        return f"https://www.amazon.com/dp/{m.group(1)}"
    return url


def _extract_price(item: dict) -> Optional[float]:
    """Try several known keys to pull a numeric price from Apify output."""
    for key in ("price", "sale_price", "current_price", "price_raw"):
        val = item.get(key)
        if val is not None:
            try:
                return float(val)
            except (TypeError, ValueError):
                continue
    price_str = item.get("price_string") or item.get("priceString") or ""
    cleaned = re.sub(r"[^\d.]", "", str(price_str))
    if cleaned:
        try:
            return float(cleaned)
        except ValueError:
            pass
    return None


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


def _get_price(url: str) -> Optional[float]:
    canonical = _normalize_amazon_url(url)

    # --- Tier 1: Gemini Search Grounding (free, no scraping) ---
    if PRICE_BACKEND == "grounding":
        try:
            from tools.google_price_fetcher import get_price_via_grounding
            price = get_price_via_grounding(canonical)
            if price is not None:
                return price
            logger.info("Grounding did not return a price. Falling back to Apify.")
        except Exception as e:
            logger.warning(f"Grounding import/call failed: {e}")

    # --- Tier 2+: Apify actors (pay-per-use) ---
    token = settings.APIFY_API_TOKEN
    if not token:
        logger.error("SCRAPE_FAILURE: Missing APIFY_API_TOKEN and grounding failed")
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


def _read_state() -> Dict[str, Any]:
    try:
        client = storage.Client()
        bucket = client.bucket(BUCKET_NAME)
        blob = bucket.blob(STATE_FILE)
        if blob.exists():
            return json.loads(blob.download_as_string())
    except Exception as e:
        logger.error(f"GCS read error: {e}")
    return {}


def _write_state(state: Dict[str, Any]) -> bool:
    try:
        client = storage.Client()
        bucket = client.bucket(BUCKET_NAME)
        bucket.blob(STATE_FILE).upload_from_string(
            json.dumps(state, indent=2), content_type="application/json"
        )
        return True
    except Exception as e:
        logger.error(f"GCS write error: {e}")
        return False


def start_tracking(url: str, channel: str) -> str:
    """Initiates price tracking for an Amazon product URL. Call when a user asks to track a product."""
    logger.info(f"Starting tracking for: {url} in {channel}")
    price = _get_price(url)
    if price is None:
        return f"Failed to retrieve the initial price for {url}. Please ensure it's a valid Amazon product URL."
    state = _read_state()
    state[url] = {"channel": channel, "price": price}
    if _write_state(state):
        return f"Now tracking {url}. Current price: ${price:.2f}. I will alert this channel if the price changes."
    return f"Failed to save tracking state for {url}."


def stop_tracking(url: str) -> str:
    """Stops tracking an Amazon product. Call when a user asks to stop tracking."""
    state = _read_state()
    if url in state:
        del state[url]
        if _write_state(state):
            return f"Successfully stopped tracking {url}."
    return f"Stopped tracking {url} (was not being tracked)."


def check_prices() -> str:
    """Checks all tracked products for price changes. Returns a JSON list of alerts."""
    state = _read_state()
    logger.info(f"Checking prices for {len(state)} tracked products.")
    alerts = []
    for url, data in state.items():
        channel = data.get("channel")
        saved_price = data.get("price")
        current_price = _get_price(url)
        if current_price is None:
            logger.warning(f"Could not retrieve price for {url}. Skipping.")
            continue
        if current_price != saved_price:
            direction = "dropped" if current_price < saved_price else "increased"
            diff = abs(current_price - saved_price)
            alerts.append({
                "channel": channel,
                "url": url,
                "message": f"Price Alert! {url} has {direction} by ${diff:.2f}. Was: ${saved_price:.2f}, Now: ${current_price:.2f}.",
            })
            state[url]["price"] = current_price
    if alerts:
        _write_state(state)
    return json.dumps(alerts)


if MOCK_MODE:
    from pydantic import BaseModel
    from google.adk.events.event import Event

    class MockShopper(Agent):
        def __init__(self, **kwargs):
            # Bypass Agent/BaseAgent logic, but satisfy Pydantic
            BaseModel.__init__(self, **kwargs)
            # Ensure tools and name are available
            self.name = kwargs.get("name", "mock_agent")
            self.tools = kwargs.get("tools", [])
        
        async def run_async(self, ctx, **kwargs):
            text_input = ""
            message = getattr(ctx, 'message', None)
            if message:
                if hasattr(message, 'text') and message.text:
                    text_input = message.text
                elif hasattr(message, 'content'):
                    content = message.content
                    parts = []
                    if isinstance(content, dict):
                        parts = content.get("parts", [])
                    elif hasattr(content, 'parts'):
                        parts = content.parts
                    
                    for part in parts:
                        if isinstance(part, dict):
                            text_input += part.get("text", "")
                        elif hasattr(part, 'text'):
                            text_input += part.text or ""

            if "Start tracking" in text_input:
                 response_text = "MOCK_MODE: Shopper Agent successfully started tracking the product!"
            else:
                 response_text = "MOCK_MODE: Shopper Agent is reachable and working! (Vertex AI is currently bypassed)."

            # Bypass LLM and yield a success event
            yield Event(
                author=self.name,
                content={"role": "model", "parts": [{"text": response_text}]}
            )

    logger.info("Initializing Shopper Agent in ULTIMATE MOCK_MODE")
    root_agent = MockShopper(
        name="shopper_agent_mock",
        model="gemini-2.5-flash",
        instruction="MOCK",
    )

else:
    root_agent = Agent(
        name="shopper_agent",
        model="gemini-2.5-flash",
        instruction=(
            "You are a Shopper Agent. Monitor prices and detect deals. "
            "Use your tools to start tracking, stop tracking, or check prices. "
            "Return the raw string output of your tools without additional markdown or fluff."
        ),
        tools=[start_tracking, stop_tracking, check_prices],
    )

app = App(
    name="shopper_agent",
    root_agent=root_agent,
    context_cache_config=ContextCacheConfig(
        ttl_seconds=1800,
        min_tokens=2048
    )
)

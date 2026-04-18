from __future__ import annotations
import logging
from google.adk import Agent
from google.adk.apps import App
from apify_client import ApifyClient
from src.settings import settings
from src.cost_management import LabeledGemini

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

MOCK_MODE = settings.MOCK_MODE

def take_product_screenshot(url: str) -> str:
    """
    Captures a high-resolution screenshot of a product page to analyze its visual features and design.
    Use this to confirm aesthetic details or find information not easily captured by text scrapers.
    """
    token = settings.APIFY_API_TOKEN
    if not token:
        logger.error("SCRAPE_FAILURE: Missing APIFY_PAT configuration.")
        return "Failed: Missing Apify token."

    try:
        client = ApifyClient(token)
        logger.info(f"Taking screenshot of: {url}")
        # Using apify/screenshot-url actor
        run = client.actor("apify/screenshot-url").call(run_input={
            "url": url,
            "waitUntil": ["networkidle2"],
            "format": "png",
            "fullPage": False
        })
        # The actor typically saves the screenshot in the default Key-Value store
        # under the key 'OUTPUT' by default, or returns it in the dataset.
        # For this specific actor, we can get the direct link if available.
        # Alternatively, we can use the run's default KV store.
        kv_store_id = run["defaultKeyValueStoreId"]
        screenshot_url = f"https://api.apify.com/v2/key-value-stores/{kv_store_id}/records/OUTPUT?disableRedirect=true"
        return f"Screenshot captured successfully. View it here: {screenshot_url}"
    except Exception as e:
        logger.error(f"SCRAPE_FAILURE screenshot: {e}")
        return f"Failed to capture screenshot due to Site Structure Changes or API error."


def visual_product_research(query: str) -> str:
    """
    Deep research tool that gathers comprehensive product information including
    specifications, pricing, user reviews, and Amazon listings from across the web.
    """
    token = settings.APIFY_API_TOKEN
    if not token:
        logger.error("SCRAPE_FAILURE: Missing APIFY_PAT configuration.")
        return "Failed: Missing Apify token."

    client = ApifyClient(token)
    results = []

    try:
        logger.info(f"Visual research: broad query for '{query}'")
        run = client.actor("apify/google-search-scraper").call(run_input={
            "queries": f"{query} specifications features price review buy",
            "resultsPerPage": 10,
            "maxPagesPerQuery": 1,
        })
        for item in client.dataset(run["defaultDatasetId"]).iterate_items():
            organic = item.get("organicResults", [])
            for result in organic:
                results.append(
                    f"Title: {result.get('title')}\n"
                    f"Description: {result.get('description')}\n"
                    f"URL: {result.get('url')}"
                )
    except Exception as e:
        logger.error(f"SCRAPE_FAILURE broad query: {e}")

    try:
        logger.info(f"Visual research: Amazon-specific query for '{query}'")
        run2 = client.actor("apify/google-search-scraper").call(run_input={
            "queries": f"site:amazon.com {query}",
            "resultsPerPage": 5,
            "maxPagesPerQuery": 1,
        })
        amazon_results = []
        for item in client.dataset(run2["defaultDatasetId"]).iterate_items():
            organic = item.get("organicResults", [])
            for result in organic:
                amazon_results.append(
                    f"[Amazon] Title: {result.get('title')}\n"
                    f"Description: {result.get('description')}\n"
                    f"URL: {result.get('url')}"
                )
        if amazon_results:
            results.append("\n--- Amazon Listings ---")
            results.extend(amazon_results)
    except Exception as e:
        logger.error(f"SCRAPE_FAILURE Amazon query: {e}")

    return "\n\n".join(results) if results else "No results found."


if MOCK_MODE:
    from pydantic import BaseModel
    from google.adk.events.event import Event

    class MockVisualResearcher(Agent):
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

            # Bypass LLM and yield a success event
            yield Event(
                author=self.name,
                content={"role": "model", "parts": [{"text": "MOCK_MODE: Visual Researcher Agent is reachable and working! (Vertex AI is currently bypassed)."}]}
            )

    logger.info("Initializing Visual Researcher Agent in ULTIMATE MOCK_MODE")
    root_agent = MockVisualResearcher(
        name="visual_researcher_agent_mock",
        model="gemini-2.5-flash",
        instruction="MOCK",
    )

else:
    root_agent = Agent(
        name="visual_researcher_agent",
        model=LabeledGemini(
            model="gemini-2.5-flash",
            labels={"agent": "visual-researcher", "env": "prod"}
        ),
        instruction="""
        You are a Visual Research Agent specializing in deep product analysis and visual discovery.
        When given a product name or query, perform the following:

        1. **Broad Search** — Use `visual_product_research` to find listings, specs, and reviews.
        2. **Visual Inspection** — If you find a particularly promising product page or a high-quality listing, use `take_product_screenshot` to verify its design, color options, and overall look.
        3. **Structured Report** — Produce a report with:
            - **Product Overview** — Specs and features.
            - **Visual Analysis** — Describe the product's aesthetics based on your tools.
            - **Pricing & Availability** — Across retailers.
            - **Best Amazon Link** — Crucial for the Shopper agent.

        Be concise and factual. If you can't find clear visual data, mention it.
        """,
        tools=[visual_product_research, take_product_screenshot],
    )

app = App(
    name="visual_researcher_agent",
    root_agent=root_agent,
)

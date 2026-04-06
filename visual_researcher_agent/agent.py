import os
import logging
from google.adk import Agent
from apify_client import ApifyClient

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

MOCK_MODE = os.environ.get("MOCK_MODE", "false").lower() == "true"

def visual_product_research(query: str) -> str:
    """
    Deep research tool that gathers comprehensive product information including
    specifications, pricing, user reviews, and Amazon listings from across the web.
    """
    token = os.environ.get("APIFY_PAT")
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
            results.append(
                f"Title: {item.get('title')}\n"
                f"Description: {item.get('description')}\n"
                f"URL: {item.get('url')}"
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
            amazon_results.append(
                f"[Amazon] Title: {item.get('title')}\n"
                f"Description: {item.get('description')}\n"
                f"URL: {item.get('url')}"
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
        model="gemini-1.5-pro-001",
        instruction="MOCK",
    )

else:
    root_agent = Agent(
        name="visual_researcher_agent",
        model="gemini-1.5-pro-001",
        instruction="""
        You are a Visual Research Agent specializing in deep product analysis.
        When given a product name or query, use your research tool and produce a structured report with:

        1. **Product Overview** — what it is, key specs, release date if known
        2. **Pricing** — current price range across retailers
        3. **Review Summary** — pros, cons, overall sentiment from web sources
        4. **Alternatives** — 2-3 comparable products worth considering
        5. **Best Amazon Link** — if an Amazon URL appears in the results, list it so the user can track the price with /amazon-shopper

        Be concise and factual. Do not invent specifications. If data is unavailable, say so.
        """,
        tools=[visual_product_research],
    )

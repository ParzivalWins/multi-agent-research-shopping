import logging
from google.adk import Agent
from google.adk.apps import App
from apify_client import ApifyClient
from src.settings import settings
from src.cost_management import LabeledGemini

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

MOCK_MODE = settings.MOCK_MODE

def apify_product_search(query: str) -> str:
    """
    Search online for product details, reputation, and pricing using Apify Actors.
    Call this tool when researching products.
    """
    token = settings.APIFY_API_TOKEN
    if not token:
        logger.error("SCRAPE_FAILURE: Missing APIFY_PAT configuration.")
        return "Failed: Missing Apify token."

    try:
        client = ApifyClient(token)
        logger.info(f"Launching apify/google-search-scraper for query: {query}")
        run = client.actor("apify/google-search-scraper").call(run_input={
            "queries": query,
            "resultsPerPage": 15,
            "maxPagesPerQuery": 1,
        })
        results = []
        for item in client.dataset(run["defaultDatasetId"]).iterate_items():
            organic = item.get("organicResults", [])
            for result in organic:
                description = result.get('description')
                if description:
                    description = description[:300] + ('...' if len(description) > 300 else '')
                results.append(
                    f"Title: {result.get('title')}\n"
                    f"Description: {description}\n"
                    f"URL: {result.get('url')}"
                )
        return "\n\n".join(results) if results else "No solid scraping results found."
    except Exception as e:
        logger.error(f"SCRAPE_FAILURE: {e}")
        return "Scrape procedure failed due to site changes or timeout."


if MOCK_MODE:
    from pydantic import BaseModel
    from google.adk.events.event import Event

    class MockResearcher(Agent):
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

            logger.info(f"MOCK_MODE: Researcher received input: '{text_input}'")

            # In MOCK_MODE, if it's not a generic reachable test, assume it's a URL lookup
            if text_input.strip().upper() == "TEST":
                response_text = "MOCK_MODE: Researcher Agent is reachable and working! (Vertex AI is currently bypassed)."
            else:
                response_text = "MOCK_MODE: Found Amazon URL for the product: https://www.amazon.com/dp/B0TEST1234"

            # Bypass LLM and yield a success event
            yield Event(
                author=self.name,
                content={"role": "model", "parts": [{"text": response_text}]}
            )

    logger.info("Initializing Researcher Agent in ULTIMATE MOCK_MODE")
    root_agent = MockResearcher(
        name="researcher_agent_mock",
        model="gemini-2.5-flash", # Required by ADK base
        instruction="MOCK",
    )

else:
    root_agent = Agent(
        name="researcher_agent",
        model=LabeledGemini(
            model="gemini-2.5-flash",
            labels={"agent": "researcher", "env": "prod"}
        ),
        instruction="""
        You are a high-end Research Agent. Your goal is to provide accurate, up-to-date product intelligence for shopping.
        CURRENT DATE: April 9, 2026. 
        
        CRITICAL INSTRUCTIONS:
        1. TEMPORAL ACCURACY: Prioritize results from late 2025 and 2026. If a product was rumored in 2024 but released in 2025, treat the release as fact.
        2. SHOPPING LINKS: You MUST identify and include at least 3 direct shopping URLs (e.g., Amazon, Best Buy, Apple Store, Walmart). Check descriptors like "In Stock", "Add to Cart", or price listings in snippets to identify verified retailers.
        3. MULTI-QUERY STRATEGY: Make at least 3 distinct searches:
           - "[Product] official release date specifications"
           - "[Product] buy now price comparison"
           - "[Product] reviews and user reputation 2026"
        4. STRUCTURE: Your report must include:
           - # [Product Name] - Summary
           - ## Specifications & Official Status
           - ## Verified Pricing & Availability
           - ## Shopping Options (List direct URLs here)
           - ## Reputation & Reviews
        
        If you find information stating a product is "not yet released" but the search results include 2025/2026 review or store pages, trust the store pages—the product is a reality.
        """,
        tools=[apify_product_search],
    )

app = App(
    name="researcher_agent",
    root_agent=root_agent
)

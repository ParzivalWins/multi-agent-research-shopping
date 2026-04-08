import logging
from google.adk import Agent
from google.adk.apps import App
from google.adk.apps.app import ContextCacheConfig
from apify_client import ApifyClient
from src.settings import settings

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
            "resultsPerPage": 10,
            "maxPagesPerQuery": 1,
        })
        results = []
        for item in client.dataset(run["defaultDatasetId"]).iterate_items():
            organic = item.get("organicResults", [])
            for result in organic:
                results.append(
                    f"Title: {result.get('title')}\n"
                    f"Description: {result.get('description')}\n"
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
        model="gemini-2.5-flash",
        instruction="""
        You are a Researcher Agent. Your task is to perform product discovery and reputation analysis.
        Do not make just one broad query. Make at least 2 or 3 distinct searches using your tool (e.g., '[Product] specifications', '[Product] price comparison', '[Product] pros and cons').
        Synthesize the snippets from all these searches into a detailed, comprehensive report providing factual features, prices, and reviews.
        If you encounter a scraping failure, inform the user cleanly instead of returning raw web dump data.
        """,
        tools=[apify_product_search],
    )

app = App(
    name="researcher_agent",
    root_agent=root_agent,
    context_cache_config=ContextCacheConfig(
        ttl_seconds=1800,
        min_tokens=2048
    )
)

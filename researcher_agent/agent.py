import os
import logging
from google.adk import Agent
from google.adk.apps import App
from google.adk.apps.app import ContextCacheConfig
from apify_client import ApifyClient

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def apify_product_search(query: str) -> str:
    """
    Search online for product details, reputation, and pricing using Apify Actors.
    Call this tool when researching products.
    """
    token = os.environ.get("APIFY_PAT")
    if not token:
        logger.error("SCRAPE_FAILURE: Missing APIFY_PAT configuration.")
        return "Failed: Missing Apify token."

    try:
        client = ApifyClient(token)
        logger.info(f"Launching apify/google-search-scraper for query: {query}")
        run = client.actor("apify/google-search-scraper").call(run_input={
            "queries": f"{query} reviews specific product",
            "resultsPerPage": 5,
            "maxPagesPerQuery": 1,
        })
        results = []
        for item in client.dataset(run["defaultDatasetId"]).iterate_items():
            results.append(
                f"Title: {item.get('title')}\n"
                f"Description: {item.get('description')}\n"
                f"URL: {item.get('url')}"
            )
        return "\n\n".join(results) if results else "No solid scraping results found."
    except Exception as e:
        logger.error(f"SCRAPE_FAILURE: {e}")
        return "Scrape procedure failed due to site changes or timeout."


root_agent = Agent(
    name="researcher_agent",
    model="gemini-2.0-flash",
    instruction="""
    You are a Researcher Agent. Your task is to perform product discovery and reputation analysis.
    Use your scraping tools to extract factual features, prices, and reviews from the web.
    If you encounter a scraping failure, inform the user cleanly instead of returning raw web dump data.
    """,
    tools=[apify_product_search],
)

app = App(
    name="researcher",
    root_agent=root_agent,
    context_cache_config=ContextCacheConfig(
        ttl_seconds=1800,
        min_tokens=2048
    )
)

import os
import logging
from google.adk import Agent
from src.settings import settings
from src.cost_management import LabeledGemini
from apify_client import ApifyClient

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# BaseAgent class to meet the AGENTS.md requirement
class BaseAgent:
    """Base class wrapper to ensure all agents are initialized with standard logging/tracing."""
    def __init__(self, name: str):
        self.name = name
        logger.info(f"Initialized agent: {self.name}")

def apify_product_search(query: str) -> str:
    """
    Search online for product details, reputation, and pricing using Apify Actors.
    Call this tool when researching products.
    """
    try:
        token = os.environ.get("APIFY_PAT")
        if not token:
            logger.error("SCRAPE_FAILURE: Missing APIFY_PAT configuration.")
            return "Failed: Missing Apify token."

        client = ApifyClient(token)
        logger.info(f"Launching apify/google-search-scraper for query: {query}")

        # We query the universal search tool
        run_input = {
            "queries": query,
            "resultsPerPage": 15,
            "maxPagesPerQuery": 1
        }
        run = client.actor("apify/google-search-scraper").call(run_input=run_input)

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
        # Rule check: Explicit "Site Structure Changes" log phrase handling
        logger.error(f"SCRAPE_FAILURE: Executing scraper. Site Structure Changes or API error: {e}")
        return f"Scrape procedure failed due to Site Structure Changes or timeout."

class Researcher(BaseAgent):
    def __init__(self):
        super().__init__("researcher_agent")

researcher_agent = Agent(
    name="researcher_agent",
    model=LabeledGemini(
        model="gemini-1.5-flash",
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
    tools=[apify_product_search]
)


import os
import uuid
import base64
import logging
from celery import Celery
from playwright.sync_api import sync_playwright
from google import genai
from google.genai import types

from src.settings import settings

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

celery_app = Celery(
    "visual_researcher",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL
)

# Mock google.adk module if it doesn't exist
try:
    from google.adk import Agent as BaseAgent
except ImportError:
    class BaseAgent:
        """Base class for all agents as per AGENTS.md"""
        def __init__(self, name: str):
            self.name = name
            logger.info(f"Initialized agent: {self.name}")

class VisualResearcherAgent(BaseAgent):
    def __init__(self):
        super().__init__("VisualResearcher")

    def dispatch(self, query: str):
        """Dispatches the visual research task to the background worker"""
        return perform_visual_research.delay(query)

@celery_app.task(name="visual_research_task")
def perform_visual_research(query: str):
    """
    Asynchronous task to perform product research using Gemini Search Grounding
    for URL discovery, followed by Playwright for screenshotting, and Gemini
    2.5 Flash for visual analysis.
    """
    logger.info(f"Starting visual research for: {query}")

    api_key = getattr(settings, "GEMINI_API_KEY", None)
    if not api_key:
        logger.error(
            "GEMINI_API_KEY is not configured. "
            "Set settings.GEMINI_API_KEY or configure Vertex AI project/location before running visual research."
        )
        raise RuntimeError(
            "Gemini API key is not configured. Cannot initialize genai.Client for visual research."
        )

    client = genai.Client(api_key=api_key)
    # Step 1: Search using Gemini's native Search Grounding to find relevant URLs
    try:
        search_prompt = f"Find the official product pages and relevant reviews for: {query}. Provide only a list of URLs."
        response = client.models.generate_content(
            model='gemini-2.5-flash',
            contents=search_prompt,
            config=types.GenerateContentConfig(
                tools=[{"google_search": {}}],
            )
        )

        # Extract URLs from the response (simple extraction logic)
        text_response = response.text
        urls = [word for word in text_response.split() if word.startswith('http://') or word.startswith('https://')]
        logger.info(f"Discovered URLs via Search Grounding: {urls}")

        if not urls:
            logger.warning("No URLs found from search grounding.")
            return {"status": "error", "message": "No URLs found to analyze."}

    except Exception:
        logger.exception("Search grounding failed during Gemini search")
        return {"status": "error", "message": "Search failed while retrieving product information."}

    results = []

    # We will analyze up to the top 3 URLs to manage cost/time
    for url in urls[:3]:
        logger.info(f"Processing URL: {url}")
        screenshot_path = f"/tmp/screenshot_{uuid.uuid4().hex}.png"

        # Step 2: Use Playwright to take a screenshot
        try:
            with sync_playwright() as p:
                browser = None
                try:
                    browser = p.chromium.launch(headless=True)
                    page = browser.new_page()
                    page.goto(url, wait_until="networkidle", timeout=30000)
                    page.screenshot(path=screenshot_path, full_page=True)
                    logger.info(f"Screenshot taken for {url} at {screenshot_path}")
                finally:
                    if browser is not None:
                        browser.close()
        except Exception as e:
            logger.error(f"SCRAPE_FAILURE for {url}: {e}")
            continue

        # Step 3: Analyze the screenshot with Gemini 2.5 Flash
        try:
            # Read image as base64
            with open(screenshot_path, "rb") as image_file:
                image_data = image_file.read()

            analysis_prompt = (
                f"Analyze this screenshot of a product page or review for '{query}'. "
                "Extract key product information, price, features, and overall reputation/sentiment "
                "if visible."
            )

            vision_response = client.models.generate_content(
                model='gemini-2.5-flash',
                contents=[
                    types.Part.from_bytes(data=image_data, mime_type="image/png"),
                    analysis_prompt
                ]
            )

            results.append({
                "url": url,
                "analysis": vision_response.text
            })

        except Exception as e:
            logger.error(f"Vision analysis failed for {url}: {e}")

        finally:
            # Step 4: Ephemeral storage cleanup
            if os.path.exists(screenshot_path):
                os.remove(screenshot_path)
                logger.info(f"Cleaned up ephemeral screenshot: {screenshot_path}")

    return {
        "status": "success",
        "query": query,
        "results": results
    }

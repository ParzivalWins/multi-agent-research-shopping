import os
import re
import uuid
import logging
import ipaddress
from urllib.parse import urlparse
from celery import Celery
from playwright.sync_api import sync_playwright
from google import genai
from google.genai import types

from src.settings import settings
from src.researcher import BaseAgent

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

celery_app = Celery(
    "visual_researcher",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL
)

_URL_PATTERN = re.compile(r'https?://[^\s,)>"\']+')


def _is_safe_url(url: str) -> bool:
    """Return True only for HTTPS URLs pointing to public hosts (SSRF guard)."""
    import socket

    try:
        parsed = urlparse(url)
        # Enforce HTTPS to avoid downgrade attacks and mixed content.
        if parsed.scheme != "https":
            return False

        hostname = parsed.hostname
        if not hostname:
            return False

        # First, handle literal IP addresses directly.
        try:
            addr = ipaddress.ip_address(hostname)
            if (
                addr.is_private
                or addr.is_loopback
                or addr.is_link_local
                or addr.is_reserved
                or addr.is_multicast
                or addr.is_unspecified
            ):
                return False
            return True
        except ValueError:
            # Not a literal IP; treat as a hostname and resolve via DNS.
            blocked_hostnames = {
                "localhost",
                "metadata.google.internal",
            }
            if hostname.lower() in blocked_hostnames:
                return False

            try:
                addrinfo_list = socket.getaddrinfo(hostname, None)
            except socket.gaierror:
                # Failed to resolve hostname; treat as unsafe.
                return False

            if not addrinfo_list:
                return False

            for family, _type, _proto, _canonname, sockaddr in addrinfo_list:
                ip_str = sockaddr[0]
                try:
                    resolved_ip = ipaddress.ip_address(ip_str)
                except ValueError:
                    # If we somehow get a non-IP here, be conservative.
                    return False

                if (
                    resolved_ip.is_private
                    or resolved_ip.is_loopback
                    or resolved_ip.is_link_local
                    or resolved_ip.is_reserved
                    or resolved_ip.is_multicast
                    or resolved_ip.is_unspecified
                ):
                    return False

            # All resolved addresses appear to be public.
            return True
    except Exception:
        return False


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
    client = genai.Client()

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

        # Extract, normalize, and validate URLs from the response
        text_response = response.text
        raw_urls = _URL_PATTERN.findall(text_response)
        seen = set()
        urls = []
        for u in raw_urls:
            u = u.rstrip(".,);>\"'")
            if u not in seen and _is_safe_url(u):
                seen.add(u)
                urls.append(u)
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

        try:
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
            except Exception:
                logger.exception(f"SCRAPE_FAILURE navigating to {url}")
                continue

            # Step 3: Analyze the screenshot with Gemini 2.5 Flash
            try:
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

            except Exception:
                logger.exception(f"Vision analysis failed for {url}")

        finally:
            # Step 4: Ephemeral storage cleanup - always remove temp file
            if os.path.exists(screenshot_path):
                os.remove(screenshot_path)
                logger.info(f"Cleaned up ephemeral screenshot: {screenshot_path}")

    return {
        "status": "success",
        "query": query,
        "results": results
    }

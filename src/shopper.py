import os
import logging
from google.adk import Agent
from google.adk.apps import App
from google.adk.apps.app import ContextCacheConfig
from src.cost_management import LabeledGemini

from tools.amazon_scraper import get_amazon_price
from tools.gcs_helper import (
    add_tracked_product,
    remove_tracked_product,
    get_all_tracked_products,
    update_product_price
)

logger = logging.getLogger(__name__)

import json

def start_tracking(url: str, channel: str) -> str:
    """
    Initiates tracking for an Amazon product URL. Call this when a user asks to track a product.
    Returns a status message to be sent back to Slack.
    """
    logger.info(f"Initiating tracking for: {url} in channel {channel}")

    initial_price = get_amazon_price(url)

    if initial_price is None:
        return f"Failed to retrieve the initial price for {url}. Please ensure it's a valid Amazon product URL and the site structure hasn't changed."

    success = add_tracked_product(url, channel, initial_price)

    if success:
        return f"Now tracking product at {url}. The current price is ${initial_price:.2f}. I will alert this channel if the price changes."
    else:
        return f"Failed to save tracking state for {url}."

def stop_tracking(url: str) -> str:
    """
    Stops tracking an Amazon product. Call this when a user asks to stop tracking.
    """
    success = remove_tracked_product(url)
    if success:
        return f"Successfully stopped tracking {url}."
    else:
        return f"Failed to remove tracking for {url}."

def check_prices() -> str:
    """
    Iterates over all tracked products, checks their current price against Apify,
    and returns a JSON string representing a list of alert dictionaries if there are price changes.
    Call this when asked to run the daily price check.
    """
    alerts = []
    tracked_products = get_all_tracked_products()

    logger.info(f"Checking prices for {len(tracked_products)} tracked products.")

    for url, data in tracked_products.items():
        channel = data.get("channel")
        saved_price = data.get("price")

        current_price = get_amazon_price(url)

        if current_price is None:
            logger.warning(f"Could not retrieve current price for {url}. Skipping.")
            continue

        if current_price != saved_price:
            direction = "dropped" if current_price < saved_price else "increased"
            diff = abs(current_price - saved_price)

            message = f"🚨 Price Alert! The price for {url} has {direction} by ${diff:.2f}. Old price: ${saved_price:.2f}, New price: ${current_price:.2f}."

            alerts.append({
                "channel": channel,
                "message": message,
                "url": url
            })

            # Update the state with the new price
            update_product_price(url, current_price)

    return json.dumps(alerts)

shopper_agent = Agent(
    name="shopper_agent",
    model=LabeledGemini(
        model="gemini-1.5-flash",
        labels={"agent": "shopper", "env": "prod"}
    ),
    instruction=(
        "You are a Shopper Agent. Your task is to monitor prices and detect deals. "
        "Use your tools to start tracking, stop tracking, or check prices. "
        "Always return exactly the raw string output of your tools without any additional markdown or conversational fluff."
    ),
    tools=[start_tracking, stop_tracking, check_prices]
)

app = App(
    name="shopper",
    root_agent=shopper_agent,
    context_cache_config=ContextCacheConfig(
        ttl_seconds=1800,
        min_tokens=2048
    )
)

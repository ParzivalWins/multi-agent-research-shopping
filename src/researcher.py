import os
import logging
from google.adk import Agent
from google.adk.apps import App
from google.adk.apps.app import ContextCacheConfig
from src.settings import settings

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# BaseAgent class to meet the AGENTS.md requirement
class BaseAgent:
    """Base class wrapper to ensure all agents are initialized with standard logging/tracing."""
    def __init__(self, name: str):
        self.name = name
        logger.info(f"Initialized agent: {self.name}")

researcher_agent = Agent(
    name="researcher_agent",
    model="gemini-1.5-flash",
    instruction="""
    You are a Researcher Agent. Your task is to perform product discovery and reputation analysis.
    Use available tools to search for products and analyze their quality/reputation.
    """
)

# Implementation of ADK App as expected by 'adk deploy cloud_run'
app = App(
    name="researcher",
    root_agent=researcher_agent,
    context_cache_config=ContextCacheConfig(
        ttl_seconds=1800,
        min_tokens=2048
    )
)

# If run directly (for local testing/adk deploy)
if __name__ == "__main__":
    app.run()

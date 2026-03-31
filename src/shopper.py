from google.adk import Agent
from google.adk.apps import App
from google.adk.apps.app import ContextCacheConfig

shopper_agent = Agent(
    name="shopper_agent",
    model="gemini-1.5-flash",
    instruction="You are a Shopper Agent. Your task is to monitor prices and detect deals for products identified by the Researcher Agent."
)

app = App(
    name="shopper",
    root_agent=shopper_agent,
    context_cache_config=ContextCacheConfig(
        ttl_seconds=1800,
        min_tokens=2048
    )
)

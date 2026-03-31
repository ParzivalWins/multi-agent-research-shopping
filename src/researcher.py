from google.adk import Agent
from google.adk.apps import App
from google.adk.apps.app import ContextCacheConfig

researcher_agent = Agent(
    name="researcher_agent",
    model="gemini-1.5-flash",
    instruction="You are a Researcher Agent. Your task is to discover products and analyze reputations."
)

app = App(
    name="researcher",
    root_agent=researcher_agent,
    context_cache_config=ContextCacheConfig(
        ttl_seconds=1800,
        min_tokens=2048
    )
)

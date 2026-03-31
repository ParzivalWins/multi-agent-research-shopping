from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Optional

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", case_sensitive=True)

    # App Settings
    APP_NAME: str = "MultiAgentResearchShopping"
    DEBUG: bool = False
    
    # API Keys
    SLACK_BOT_TOKEN: Optional[str] = None
    SLACK_SIGNING_SECRET: Optional[str] = None
    APIFY_API_TOKEN: Optional[str] = None
    GOOGLE_CLOUD_PROJECT: Optional[str] = None
    
    # Celery / Redis
    REDIS_URL: str = "redis://localhost:6379/0"

settings = Settings()

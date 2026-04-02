from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field
from typing import Optional

class Settings(BaseSettings):
    # App Settings
    APP_NAME: str = "MultiAgentResearchShopping"
    DEBUG: bool = False
    
    # API Keys
    SLACK_BOT_TOKEN: Optional[str] = Field(None, env="SLACK_BOT_TOKEN")
    SLACK_SIGNING_SECRET: Optional[str] = Field(None, env="SLACK_SIGNING_SECRET")
    APIFY_API_TOKEN: Optional[str] = Field(None, env="APIFY_API_TOKEN")
    GOOGLE_CLOUD_PROJECT: str = Field("geminislackmulltiagentshop", env="GOOGLE_CLOUD_PROJECT")
    GEMINI_API_KEY: Optional[str] = Field(None, env="GEMINI_API_KEY")
    
    # Celery / Redis
    # Cloud Run doesn't have localhost Redis. In production, provide REDIS_URL via env.
    REDIS_URL: str = Field("redis://localhost:6379/0", env="REDIS_URL")
    
    # Use Pydantic 2 config to ignore additional environment variables
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

settings = Settings()

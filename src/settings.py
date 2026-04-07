from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field
from typing import Optional

class Settings(BaseSettings):
    # App Settings
    APP_NAME: str = "MultiAgentResearchShopping"
    DEBUG: bool = False
    MOCK_MODE: bool = Field(True, validation_alias="MOCK_MODE")
    
    # API Keys
    SLACK_BOT_TOKEN: Optional[str] = Field(None, validation_alias="SLACK_BOT_TOKEN")
    SLACK_SIGNING_SECRET: Optional[str] = Field(None, validation_alias="SLACK_SIGNING_SECRET")
    APIFY_API_TOKEN: Optional[str] = Field(None, validation_alias="APIFY_PAT")
    GOOGLE_CLOUD_PROJECT: str = Field("geminislackmulltiagentshop", validation_alias="GOOGLE_CLOUD_PROJECT")
    GEMINI_API_KEY: Optional[str] = Field(None, validation_alias="GEMINI_API_KEY")
    SHOPPER_STATE_BUCKET: str = Field("geminislackmulltiagentshop-shopper-state", validation_alias="SHOPPER_STATE_BUCKET")
    
    # Celery / Redis
    # Cloud Run doesn't have localhost Redis. In production, provide REDIS_URL via env.
    REDIS_URL: str = Field("redis://localhost:6379/0", validation_alias="REDIS_URL")
    
    # Use Pydantic 2 config to ignore additional environment variables
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

settings = Settings()

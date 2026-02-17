from functools import lru_cache
from typing import Optional

from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    APP_NAME: str = "speech-to-text-backend"
    ENV: str = "development"  
    LOG_LEVEL: str = "INFO"  
    LOG_FORMAT: str = "json" 

    HOST: str = "0.0.0.0"
    PORT: int = 8000
    DATABASE_URL: Optional[str] = None

    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", case_sensitive=False
    )

@lru_cache()
def get_settings() -> Settings:
    """Cached settings instance for the app."""
    return Settings()

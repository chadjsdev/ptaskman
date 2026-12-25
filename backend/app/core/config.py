"""
FastAPI Application Configuration
Loads settings from environment or Google Secret Manager
"""

import os
from typing import List, Optional
from pydantic_settings import BaseSettings, SettingsConfigDict
from google.cloud import secretmanager
import logging

logger = logging.getLogger(__name__)


class Settings(BaseSettings):
    """Application settings"""

    model_config = SettingsConfigDict(
        env_file=".env.local",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore"
    )

    # Application
    app_name: str = "PTaskMan API"
    app_version: str = "1.0.0"
    environment: str = "development"
    debug: bool = False

    # Server
    api_host: str = "0.0.0.0"
    api_port: int = 8000

    # Database
    database_url: str

    # CORS
    api_cors_origins: str = "http://localhost:5173,http://localhost:3000"

    # Better Auth
    better_auth_url: str = "http://localhost:3001"
    better_auth_secret: Optional[str] = None

    # Google Cloud
    gcp_project_id: Optional[str] = None
    gcp_region: str = "us-central1"

    # Logging
    log_level: str = "INFO"

    @property
    def cors_origins_list(self) -> List[str]:
        """Parse CORS origins from comma-separated string"""
        return [origin.strip() for origin in self.api_cors_origins.split(",")]


class SecretManager:
    """Google Cloud Secret Manager integration"""

    def __init__(self, project_id: Optional[str] = None):
        self.project_id = project_id or os.getenv("GCP_PROJECT_ID")
        self.environment = os.getenv("ENVIRONMENT", "development")

        if self.environment == "production" and self.project_id:
            self.client = secretmanager.SecretManagerServiceClient()
            logger.info("Using Google Cloud Secret Manager")
        else:
            self.client = None
            logger.info("Using .env.local for secrets")

    def get_secret(self, secret_name: str, default: Optional[str] = None) -> Optional[str]:
        """Get secret from Secret Manager or environment"""
        if self.environment == "development" or not self.client:
            return os.getenv(secret_name, default)

        try:
            secret_path = f"projects/{self.project_id}/secrets/{secret_name}/versions/latest"
            response = self.client.access_secret_version(request={"name": secret_path})
            return response.payload.data.decode("UTF-8")
        except Exception as e:
            logger.warning(f"Failed to load secret '{secret_name}': {e}")
            return os.getenv(secret_name, default)


# Global settings instance
_settings: Optional[Settings] = None


def get_settings() -> Settings:
    """Get cached settings instance"""
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings

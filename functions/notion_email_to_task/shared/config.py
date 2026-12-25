"""
Shared configuration management for Cloud Functions.
Handles loading secrets from Google Secret Manager (production) or .env.local (development).
"""

import os
from typing import Optional
from pydantic_settings import BaseSettings, SettingsConfigDict
from google.cloud import secretmanager
from dotenv import load_dotenv
import logging

logger = logging.getLogger(__name__)

# Detect if running in Cloud Functions/Cloud Run (K_SERVICE is set by GCP)
_is_cloud_environment = os.getenv("K_SERVICE") is not None or os.getenv("FUNCTION_TARGET") is not None

# Only load .env.local for local development
if not _is_cloud_environment:
    load_dotenv(".env.local")
    logger.info("Loaded .env.local for local development")


class Settings(BaseSettings):
    """Base settings that can load from .env.local or Secret Manager"""

    model_config = SettingsConfigDict(
        env_file=".env.local" if not _is_cloud_environment else None,
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore"
    )

    # Environment
    environment: str = "development"
    gcp_project_id: Optional[str] = None
    gcp_region: str = "us-central1"

    # Database (optional - if not set, job tracking is disabled)
    database_url: Optional[str] = None

    # Logging
    log_level: str = "INFO"


class SecretManager:
    """
    Utility class for loading secrets from Google Secret Manager.
    Falls back to environment variables for local development.
    """

    def __init__(self, project_id: Optional[str] = None):
        self.project_id = project_id or os.getenv("GCP_PROJECT_ID")
        self.environment = os.getenv("ENVIRONMENT", "development")

        if self.environment == "production" and self.project_id:
            self.client = secretmanager.SecretManagerServiceClient()
        else:
            self.client = None
            logger.info("Running in development mode - using .env.local for secrets")

    def get_secret(self, secret_name: str, default: Optional[str] = None) -> Optional[str]:
        """
        Get a secret from Secret Manager (production) or environment variable (development).

        Args:
            secret_name: Name of the secret (e.g., "FASTMAIL_API_TOKEN")
            default: Default value if secret not found

        Returns:
            Secret value or default
        """
        # In development, use environment variables
        if self.environment == "development" or not self.client:
            value = os.getenv(secret_name, default)
            if value:
                logger.debug(f"Loaded secret '{secret_name}' from environment")
            return value

        # In production, use Secret Manager
        try:
            secret_path = f"projects/{self.project_id}/secrets/{secret_name}/versions/latest"
            response = self.client.access_secret_version(request={"name": secret_path})
            value = response.payload.data.decode("UTF-8")
            logger.debug(f"Loaded secret '{secret_name}' from Secret Manager")
            return value
        except Exception as e:
            logger.warning(f"Failed to load secret '{secret_name}' from Secret Manager: {e}")
            # Fallback to environment variable
            return os.getenv(secret_name, default)


def get_settings() -> Settings:
    """Get application settings (cached)"""
    return Settings()


def get_secret_manager() -> SecretManager:
    """Get Secret Manager instance"""
    settings = get_settings()
    return SecretManager(project_id=settings.gcp_project_id)

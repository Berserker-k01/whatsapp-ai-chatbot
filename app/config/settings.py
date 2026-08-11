"""
Centralized application configuration.

All environment-dependent values (server settings, CORS, logging, etc.)
are declared here as typed fields. No other module should call
os.getenv() directly -- everything flows through this single Settings
object so configuration stays predictable and testable.
"""

from functools import lru_cache
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    Typed application settings, populated from environment variables
    (and a local .env file during development).
    """

    # ---- Application ----
    app_name: str = "WhatsApp AI Bot Backend"
    app_env: str = "development"
    app_version: str = "1.0.0"
    debug: bool = True

    # ---- Server ----
    host: str = "0.0.0.0"
    port: int = 8000

    # ---- API ----
    api_v1_prefix: str = "/api/v1"

    # ---- CORS ----
    allowed_origins: str = "http://localhost:3000,http://localhost:8000,http://localhost:5173"

    # ---- Logging ----
    log_level: str = "INFO"

    # ---- Database ----
    database_url: str = "sqlite+aiosqlite:///./app.db"
    database_echo: bool = False

    # ---- WhatsApp Cloud API ----
    whatsapp_verify_token: str = "change-me-to-a-random-secret-string"
    whatsapp_access_token: str = ""
    whatsapp_phone_number_id: str = ""
    whatsapp_business_account_id: str = ""
    whatsapp_api_version: str = "v21.0"
    whatsapp_app_secret: str = ""

    # ---- AI Integration (Gemini) ----
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.1-flash-lite"
    ai_auto_reply_enabled: bool = True
    ai_max_history_messages: int = 20

    # ---- Admin Dashboard Auth (Phase 5) ----
    admin_username: str = "admin"
    admin_password: str = "change-me-please"
    jwt_secret_key: str = "change-me-to-a-random-secret-key"
    jwt_expiry_minutes: int = 120

    # Tells pydantic-settings where to load values from and how to
    # parse the .env file (UTF-8, ignore unknown/extra keys).
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    @property
    def cors_origins_list(self) -> List[str]:
        """
        Converts the comma-separated ALLOWED_ORIGINS string into a
        clean list of origins for FastAPI's CORSMiddleware.
        """
        return [origin.strip() for origin in self.allowed_origins.split(",") if origin.strip()]

    @property
    def is_production(self) -> bool:
        """Convenience flag used to toggle production-only behavior."""
        return self.app_env.lower() == "production"

    @property
    def whatsapp_api_base_url(self) -> str:
        """
        Builds the Graph API base URL for this configured version, e.g.
        https://graph.facebook.com/v21.0 -- centralizing this means
        the API version only needs to change in one place (.env).
        """
        return f"https://graph.facebook.com/{self.whatsapp_api_version}"


@lru_cache
def get_settings() -> Settings:
    """
    Returns a cached Settings instance.

    lru_cache ensures the .env file is parsed only once per process,
    and every part of the app that calls get_settings() shares the
    same Settings object instead of re-reading the environment.
    """
    return Settings()

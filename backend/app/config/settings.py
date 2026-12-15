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
    # Graph API host; only changed to point tests at a local stand-in for Meta.
    whatsapp_graph_url: str = "https://graph.facebook.com"
    whatsapp_app_secret: str = ""

    # ---- Shared Wasell number ----
    # The number configured above (WHATSAPP_PHONE_NUMBER_ID) is shared by every business that has
    # not connected a number of its own. Customers pick a business with its code ("#CODE").
    # Digits of that number, used to build each business's wa.me link and QR code.
    whatsapp_shared_number: str = ""
    # Language of the messages sent before a business is chosen (en, fr, es, ru).
    shared_number_language: str = "fr"
    # Templates and broadcast campaigns on the shared number. Off by default: one business's
    # campaign could get the number reported and limited for everyone. Turn on for a single-business install.
    shared_number_campaigns: bool = False

    # ---- Meta Embedded Signup ("Connect WhatsApp" in one click) ----
    # App ID of the Meta app (its secret is WHATSAPP_APP_SECRET), and the configuration ID created
    # under Facebook Login for Business. Leave empty to hide the button.
    meta_app_id: str = ""
    meta_es_config_id: str = ""

    # ---- QR code connection (Evolution API, unofficial) ----
    # A business links its own WhatsApp by scanning a QR code, like WhatsApp Web. Not approved by Meta:
    # the number can be banned, so it is opt-in, campaigns are off and every send goes through the limits below.
    # Leave EVOLUTION_API_URL empty to hide the option.
    evolution_api_url: str = ""
    evolution_api_key: str = ""
    # How Evolution API reaches this backend for its webhook (from Docker: http://host.docker.internal:8000).
    evolution_webhook_base_url: str = "http://host.docker.internal:8000"
    # Sending limits per connected number. Warm-up: lower daily cap during the first days after linking.
    qr_warmup_days: int = 7
    qr_daily_limit_warmup: int = 150
    qr_daily_limit: int = 400
    qr_hourly_limit: int = 60
    qr_per_minute_limit: int = 6
    qr_per_contact_hourly_limit: int = 15
    # Minimum pause between two messages from the same number, plus a random extra up to the jitter.
    qr_min_gap_seconds: float = 3.0
    qr_gap_jitter_seconds: float = 2.0
    # Only message people who wrote to the business within this window (no cold outreach).
    qr_contact_window_hours: int = 72
    # Messages older than this when they reach Wasell (history synced on link) are stored but never answered.
    qr_max_message_age_seconds: int = 180

    # ---- AI Integration (Gemini) ----
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.1-flash-lite"
    gemini_embedding_model: str = "gemini-embedding-001"
    knowledge_max_upload_mb: int = 10
    ai_auto_reply_enabled: bool = True
    ai_max_history_messages: int = 20

    # ---- Exchange rates (display only: amounts stay in the business currency) ----
    fx_rates_url: str = "https://open.er-api.com/v6/latest/USD"
    fx_cache_hours: int = 12

    # ---- Credit purchases (Tchin: Mobile Money and crypto, West Africa, amounts in F CFA) ----
    # Keys of the Tchin application (tchin.tech/api). Leave empty to hide online purchase.
    tchin_public_key: str = ""
    tchin_private_key: str = ""
    # "test" (no real money) or "live". Credits are only granted for payments made in this mode.
    tchin_env: str = "test"
    tchin_api_url: str = "https://tchin.tech/api/v1"
    # Credit packs on sale, "credits:price_in_XOF" separated by commas.
    credit_packs: str = ""
    # Who pays Tchin's fee: "customer", "business" (Wasell) or "" for the Tchin app's own setting.
    tchin_fees_payer: str = ""
    # Public HTTPS addresses, used for Tchin's webhook (API) and the return page (dashboard).
    # Tchin refuses localhost: leave PUBLIC_API_URL empty in development, payments are then checked on return.
    public_api_url: str = ""
    public_app_url: str = ""

    # ---- Dashboard auth ----
    # The platform super admin is created at startup from these values if no super admin exists yet.
    superadmin_email: str = "superadmin@wasell.local"
    superadmin_password: str = ""
    # Legacy single-admin password (Phase 5), used for the super admin when SUPERADMIN_PASSWORD is empty.
    admin_password: str = "change-me-please"
    jwt_secret_key: str = "change-me-to-a-random-secret-key"
    jwt_expiry_minutes: int = 120

    # ---- SaaS ----
    allow_public_signup: bool = True
    signup_free_credits: int = 100
    # Credits charged for each AI reply sent on WhatsApp and each dashboard assistant answer.
    ai_reply_credit_cost: int = 1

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
        return f"{self.whatsapp_graph_url.rstrip('/')}/{self.whatsapp_api_version}"


@lru_cache
def get_settings() -> Settings:
    """
    Returns a cached Settings instance.

    lru_cache ensures the .env file is parsed only once per process,
    and every part of the app that calls get_settings() shares the
    same Settings object instead of re-reading the environment.
    """
    return Settings()

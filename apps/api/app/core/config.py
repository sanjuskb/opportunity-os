from typing import Any

from pydantic import AliasChoices, Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    ENVIRONMENT: str = "development"
    DEBUG: bool = True
    LOG_LEVEL: str = "INFO"
    APP_NAME: str = "Opportunity OS API"

    @field_validator("DEBUG", mode="before")
    @classmethod
    def parse_debug(cls, v: Any) -> bool:
        if isinstance(v, str):
            return v.lower() in ("true", "1", "t", "yes", "y", "debug")
        return bool(v)

    # CORS
    CORS_ORIGINS: list[str] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ]

    # Database & Storage
    DATABASE_URL: str = "postgresql+asyncpg://postgres:postgres@localhost:54322/postgres"
    REDIS_URL: str = "redis://localhost:6379/0"
    SUPABASE_STORAGE_BUCKET: str = "resumes"
    LOCAL_RESUME_STORAGE_DIR: str = "./test-results/resumes"

    # Supabase Auth (exclusive identity provider)
    SUPABASE_URL: str = Field(
        default="",
        validation_alias=AliasChoices("SUPABASE_URL", "NEXT_PUBLIC_SUPABASE_URL"),
    )
    SUPABASE_ANON_KEY: str = Field(
        default="",
        validation_alias=AliasChoices(
            "SUPABASE_ANON_KEY",
            "NEXT_PUBLIC_SUPABASE_ANON_KEY",
            "NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY",
            "SUPABASE_PUBLISHABLE_KEY",
        ),
    )
    SUPABASE_SERVICE_ROLE_KEY: str = Field(
        default="",
        validation_alias=AliasChoices("SUPABASE_SERVICE_ROLE_KEY", "SUPABASE_SECRET_KEY"),
    )
    SUPABASE_JWT_SECRET: str = Field(
        default="",
        validation_alias=AliasChoices("SUPABASE_JWT_SECRET", "JWT_SECRET"),
    )
    SUPABASE_JWT_AUDIENCE: str = "authenticated"
    SUPABASE_JWT_ISSUER: str = ""
    SUPABASE_JWKS_URL: str = ""

    # Voice WebSocket Ticket & Frame Limits
    VOICE_TICKET_TTL_SECONDS: int = 30
    VOICE_MAX_MESSAGE_BYTES: int = 65536

    # Background Worker (ARQ & ML Runtime)
    ARQ_MAX_CONCURRENT_TASKS: int = 1
    ARQ_TASK_TIMEOUT_SECONDS: int = 300
    ARQ_MAX_TRIES: int = 3
    EMBEDDING_BACKFILL_BATCH_SIZE: int = 50
    EMBEDDING_STALE_PENDING_SECONDS: int = 600
    TORCH_NUM_THREADS: int = 4
    ML_MATCHING_MODEL_PATH: str = "ml/artifacts/minilm-nexteras-v1"
    ML_MAX_LOADED_MODELS: int = 1
    ENABLE_PRETRAINED_NLI: bool = False

    # AI & Providers
    GEMINI_API_KEY: str = ""
    GEMINI_FALLBACK_API_KEYS: str = ""
    GEMINI_MODEL: str = "gemini-3-flash-preview"
    GEMINI_FALLBACK_MODELS: str = (
        "gemini-3.1-flash-lite,gemini-3.1-flash-lite-preview,gemini-2.5-flash"
    )
    GEMINI_EMBEDDING_MODEL: str = "gemini-embedding-001"
    GEMINI_LIVE_MODEL: str = "gemini-2.5-flash-native-audio-preview-12-2025"
    GEMINI_LIVE_WEBSOCKET_URL: str = (
        "wss://generativelanguage.googleapis.com/ws/"
        "google.ai.generativelanguage.v1beta.GenerativeService.BidiGenerateContent"
    )
    SARVAM_API_KEY: str = ""
    SARVAM_API_BASE_URL: str = "https://api.sarvam.ai"
    SARVAM_STT_MODEL: str = "saaras:v4"
    SARVAM_TTS_MODEL: str = "bulbul:v3"
    SARVAM_TTS_SPEAKER: str = "shubh"
    SARVAM_TIMEOUT_SECONDS: float = 20.0
    OLOSTEP_API_KEY: str = ""
    OLOSTEP_API_BASE_URL: str = "https://api.olostep.com/v1"
    OLOSTEP_WEBHOOK_SECRET: str = ""
    OLOSTEP_ALLOWED: bool = False
    OLOSTEP_CRON_ENABLED: bool = False
    OLOSTEP_MAX_QUERIES_PER_RUN: int = 2
    OLOSTEP_MAX_RESULTS_PER_RUN: int = 12
    OLOSTEP_MAX_RUN_DURATION_SECONDS: int = 120
    OLOSTEP_COOLDOWN_SECONDS: int = 60
    CRUSTDATA_API_KEY: str = ""
    CRUSTDATA_API_BASE_URL: str = "https://api.crustdata.com"
    CRUSTDATA_API_VERSION: str = "2025-11-01"

    @field_validator("OLOSTEP_ALLOWED", "OLOSTEP_CRON_ENABLED", mode="before")
    @classmethod
    def parse_fail_closed_flag(cls, v: Any) -> bool:
        if isinstance(v, bool):
            return v
        if isinstance(v, str):
            return v.strip().lower() in ("true", "1", "t", "yes", "y")
        return False

    # Security, Rate Limiting, Governance & Playwright Sandbox
    RATE_LIMIT_REQUESTS_PER_MINUTE: int = 60
    PLAYWRIGHT_HEADLESS: bool = True
    PLAYWRIGHT_TIMEOUT_MS: int = 30000
    PLAYWRIGHT_SCREENSHOT_DIR: str = "./test-results/screenshots"
    PLAYWRIGHT_STORAGE_STATE_DIR: str = "./test-results/storage"
    PLAYWRIGHT_SANDBOX_ALLOWED_HOSTS: str = "localhost,127.0.0.1"
    SANDBOX_PORTAL_BASE_URL: str = "http://127.0.0.1:3000"
    NEXT_PUBLIC_APP_URL: str = "http://localhost:3000"
    PORTAL_INVITE_CODE: str = ""
    RESEND_API_KEY: str = ""

    # Observability & Analytics
    SENTRY_DSN: str = ""
    POSTHOG_API_KEY: str = ""
    POSTHOG_HOST: str = "https://us.i.posthog.com"

    # n8n Automation & Signed Webhooks
    N8N_WEBHOOK_BASE_URL: str = ""
    N8N_WORKFLOW_WEBHOOK_PATHS: str = ""
    WEBHOOK_HMAC_SECRET: str = ""
    WEBHOOK_HMAC_PREVIOUS_SECRET: str = ""
    WEBHOOK_REPLAY_WINDOW_SECONDS: int = 300
    N8N_SERVICE_TOKEN: str = ""
    N8N_SERVICE_TOKEN_PREVIOUS: str = ""
    UNSUBSCRIBE_SIGNING_SECRET: str = ""
    OUTBOX_DISPATCH_BATCH_SIZE: int = 25

    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT.strip().lower() == "production"

    @property
    def sandbox_allowed_hosts(self) -> tuple[str, ...]:
        return tuple(
            h.strip().lower() for h in self.PLAYWRIGHT_SANDBOX_ALLOWED_HOSTS.split(",") if h.strip()
        )

    @property
    def gemini_api_keys(self) -> list[str]:
        if (
            "GEMINI_API_KEY" in self.model_fields_set
            and not self.GEMINI_API_KEY.strip()
            and "GEMINI_FALLBACK_API_KEYS" not in self.model_fields_set
        ):
            return []
        keys: list[str] = []
        for raw in [self.GEMINI_API_KEY, *self.GEMINI_FALLBACK_API_KEYS.split(",")]:
            cleaned = raw.strip()
            if cleaned and cleaned not in keys:
                keys.append(cleaned)
        return keys

    @property
    def effective_jwt_issuer(self) -> str:
        """Return configured issuer or derive Supabase Auth issuer from SUPABASE_URL."""
        if self.SUPABASE_JWT_ISSUER:
            return self.SUPABASE_JWT_ISSUER.rstrip("/")
        if self.SUPABASE_URL:
            return f"{self.SUPABASE_URL.rstrip('/')}/auth/v1"
        return ""

    @property
    def effective_jwks_url(self) -> str:
        """Return configured JWKS URL or derive it from SUPABASE_URL."""
        if self.SUPABASE_JWKS_URL:
            return self.SUPABASE_JWKS_URL
        if self.SUPABASE_URL:
            return f"{self.SUPABASE_URL.rstrip('/')}/auth/v1/.well-known/jwks.json"
        return ""

    @model_validator(mode="after")
    def enforce_production_safety(self) -> "Settings":
        """Ensure safe defaults and fail closed on unsafe production configuration."""
        if self.is_production:
            if "DEBUG" not in self.model_fields_set:
                self.DEBUG = False
            elif self.DEBUG:
                raise ValueError("DEBUG must be false when ENVIRONMENT=production.")

            if not self.effective_jwt_issuer:
                raise ValueError(
                    "SUPABASE_URL or SUPABASE_JWT_ISSUER must be configured when ENVIRONMENT=production."
                )

            if not self.REDIS_URL.strip():
                raise ValueError("REDIS_URL must be configured when ENVIRONMENT=production.")

            if self.N8N_WEBHOOK_BASE_URL.strip():
                if len(self.WEBHOOK_HMAC_SECRET.strip()) < 32:
                    raise ValueError(
                        "WEBHOOK_HMAC_SECRET (>= 32 chars) must be configured when N8N_WEBHOOK_BASE_URL is enabled in production."
                    )
                if len(self.N8N_SERVICE_TOKEN.strip()) < 32:
                    raise ValueError(
                        "N8N_SERVICE_TOKEN (>= 32 chars) must be configured when N8N_WEBHOOK_BASE_URL is enabled in production."
                    )

        return self

    model_config = SettingsConfigDict(
        env_file=(".env", "../../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()

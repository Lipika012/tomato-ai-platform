
from decimal import Decimal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Tomato AI Platform"
    app_env: str = "development"
    debug: bool = False

    api_host: str = "127.0.0.1"
    api_port: int = 8000

    database_url: str
    redis_url: str

    openai_api_key: str = ""
    gemini_api_key: str = ""

    default_llm_provider: str = "openai"
    request_timeout_seconds: int = 30

    # Model pricing: USD per 1 million tokens.
    fallback_gpt_4o_mini: str = ""
    fallback_gemini_2_5_flash: str = ""

    # None means pricing has not been configured.
    openai_gpt_4o_mini_input_usd_per_1m: Decimal | None = None
    openai_gpt_4o_mini_output_usd_per_1m: Decimal | None = None

    gemini_2_5_flash_input_usd_per_1m: Decimal | None = None
    gemini_2_5_flash_output_usd_per_1m: Decimal | None = None

    # INR conversion rate: INR per 1 USD.
    # None means conversion has not been configured.
    usd_to_inr: Decimal | None = None

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )
    semantic_cache_enabled: bool = False
    semantic_cache_threshold: float = 0.8
    semantic_cache_ttl_seconds: int = 3600
    cors_origins: list[str] = ["http://localhost:3000"]



settings = Settings()

"""Configuration settings for Scenery."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # OpenAI
    openai_api_key: str

    # Database URL (shared "scenery" DB for products, dashboard, c322 shift reports) - uses psycopg3 driver
    db_url: str = "postgresql+psycopg://postgres:postgres@127.0.0.1:5432/scenery"

    # Embedding model (using 3072 dims for better quality)
    # text-embedding-3-large provides better semantic understanding
    # Note: Must match Phoenix's embedding dimensions
    embedding_model: str = "text-embedding-3-large"
    embedding_dimensions: int = 3072

    # Chat model
    chat_model: str = "gpt-4o-mini"

    # Search settings
    search_top_k: int = 5

    # MCP server settings
    mcp_server_command: str = "scenery-mcp"

    # Telegram bot
    telegram_bot_token: str | None = None

    # Phoenix internal API (for order creation so LiveView real-time updates work)
    phoenix_api_url: str | None = None  # e.g. http://127.0.0.1:4000
    phoenix_internal_api_key: str | None = None

    # Django/DRF internal API (scnr - preferred when set)
    django_api_url: str | None = None  # e.g. http://127.0.0.1:8000
    django_internal_api_key: str | None = None

    delivery_available: bool = True


@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()

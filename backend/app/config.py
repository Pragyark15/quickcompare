"""All configuration comes from environment variables (or backend/.env)."""
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
DEV_SECRET = "dev-only-secret-change-me-before-deploying"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", extra="ignore")

    app_env: str = "development"
    database_url: str = f"sqlite:///{BACKEND_DIR / 'quickcompare.db'}"
    secret_key: str = DEV_SECRET
    token_minutes: int = 720
    cors_origins: str = "http://localhost:5173"
    seed_demo_data: bool = True
    refresh_minutes: int = 15  # 0 turns the scheduled price refresh off

    # Optional AI search. Without a key the rule-based parser is used.
    anthropic_api_key: str = ""
    ai_model: str = "claude-haiku-5-5"

    # Optional permitted partner/official JSON feed, e.g. ZEPTO feed from a data provider.
    feed_platform: str = ""
    feed_url: str = ""
    feed_token: str = ""


settings = Settings()

if settings.app_env == "production":
    if settings.secret_key == DEV_SECRET or len(settings.secret_key) < 32:
        raise RuntimeError("Set a SECRET_KEY of at least 32 characters in production")
    if settings.seed_demo_data:
        raise RuntimeError("Set SEED_DEMO_DATA=false in production (demo passwords are public)")

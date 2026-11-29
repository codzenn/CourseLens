from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL

# Resolve the CourseLens repository root.
PROJECT_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    """Application configuration."""

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # PostgreSQL configuration
    postgres_db: str
    postgres_user: str
    postgres_password: SecretStr

    postgres_host: str = "127.0.0.1"

    postgres_port: int = Field(
        default=5433,
        ge=1,
        le=65535,
    )

    # SQLAlchemy configuration
    database_echo: bool = False

    # Answer-generation provider configuration
    llm_provider: str = Field(default="openai", min_length=1)
    llm_model: str = Field(default="gpt-6-luna", min_length=1)
    openai_api_key: SecretStr | None = None
    llm_timeout_seconds: float = Field(default=30.0, gt=0)
    llm_max_retries: int = Field(default=2, ge=0, le=5)
    llm_input_token_budget: int = Field(default=12_000, ge=256)
    llm_history_token_budget: int = Field(default=2_000, ge=0)
    llm_output_token_budget: int = Field(default=1_200, ge=1)
    llm_max_sources: int = Field(default=12, ge=1, le=100)
    llm_tokenizer_encoding: str = Field(default="o200k_base", min_length=1)
    llm_min_source_similarity: float | None = Field(
        default=None,
        ge=-1.0,
        le=1.0,
    )

    @property
    def database_url(self) -> URL:
        """Build a safely escaped async PostgreSQL URL."""

        return URL.create(
            drivername="postgresql+asyncpg",
            username=self.postgres_user,
            password=self.postgres_password.get_secret_value(),
            host=self.postgres_host,
            port=self.postgres_port,
            database=self.postgres_db,
        )


settings = Settings()

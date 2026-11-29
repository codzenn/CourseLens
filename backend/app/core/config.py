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

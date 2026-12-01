from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, model_validator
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
    postgres_password: SecretStr | None = None
    postgres_password_file: Path | None = None

    postgres_host: str = "127.0.0.1"

    postgres_port: int = Field(
        default=5433,
        ge=1,
        le=65535,
    )

    # SQLAlchemy configuration
    database_echo: bool = False
    database_pool_size: int = Field(default=5, ge=1, le=50)
    database_max_overflow: int = Field(default=10, ge=0, le=100)
    database_pool_timeout_seconds: float = Field(default=30.0, gt=0)

    # OIDC bearer-token validation. All values are required before protected
    # routes are enabled; the audience must identify this API.
    oidc_issuer: str | None = None
    oidc_audience: str | None = None
    oidc_jwks_url: str | None = None
    oidc_allowed_algorithms: list[str] = Field(
        default_factory=lambda: ["RS256", "ES256"]
    )
    oidc_clock_skew_seconds: int = Field(default=30, ge=0, le=120)
    api_rate_limit_per_minute: int = Field(default=600, ge=1)
    api_chat_rate_limit_per_minute: int = Field(default=30, ge=1)
    api_upload_rate_limit_per_minute: int = Field(default=10, ge=1)
    api_max_upload_bytes: int = Field(default=5_000_000, ge=1_024)
    api_max_upload_files: int = Field(default=10, ge=1, le=50)
    api_max_upload_batch_bytes: int = Field(default=20_000_000, ge=1_024)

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

    # Advanced retrieval configuration
    retrieval_top_k: int = Field(default=5, ge=1, le=100)
    retrieval_candidate_pool_size: int = Field(default=40, ge=1, le=100)
    retrieval_rrf_constant: int = Field(default=60, ge=1)
    retrieval_dense_weight: float = Field(default=1.0, gt=0)
    retrieval_lexical_weight: float = Field(default=1.0, gt=0)
    retrieval_strategy: Literal["dense", "lexical", "hybrid"] = "hybrid"
    retrieval_reranking_enabled: bool = False
    retrieval_reranker_model: str = Field(
        default="cross-encoder/ms-marco-MiniLM-L6-v2",
        min_length=1,
    )
    retrieval_reranker_device: str = Field(default="auto", min_length=1)
    retrieval_reranker_batch_size: int = Field(default=16, ge=1, le=256)
    retrieval_max_correction_attempts: int = Field(default=1, ge=0, le=2)
    retrieval_minimum_evidence_similarity: float | None = Field(
        default=None,
        ge=-1.0,
        le=1.0,
    )
    retrieval_minimum_reranker_score: float | None = None
    retrieval_query_transformation_enabled: bool = False
    retrieval_query_decomposition_enabled: bool = True
    retrieval_query_history_character_limit: int = Field(default=6_000, ge=1)

    # Optional local trace sink. Content capture requires explicit opt-in.
    rag_trace_enabled: bool = False
    rag_trace_path: Path = PROJECT_ROOT / "var" / "rag-traces.jsonl"
    rag_trace_include_content: bool = False

    @model_validator(mode="before")
    @classmethod
    def load_postgres_password_file(cls, values: object) -> object:
        if not isinstance(values, dict):
            return values
        if values.get("postgres_password"):
            return values
        password_file = values.get("postgres_password_file")
        if password_file:
            values["postgres_password"] = Path(password_file).read_text(
                encoding="utf-8"
            ).strip()
        if not values.get("postgres_password"):
            raise ValueError("POSTGRES_PASSWORD or POSTGRES_PASSWORD_FILE is required")
        return values

    @property
    def database_url(self) -> URL:
        """Build a safely escaped async PostgreSQL URL."""

        if self.postgres_password is None:
            raise ValueError("POSTGRES_PASSWORD or POSTGRES_PASSWORD_FILE is required")
        return URL.create(
            drivername="postgresql+asyncpg",
            username=self.postgres_user,
            password=self.postgres_password.get_secret_value(),
            host=self.postgres_host,
            port=self.postgres_port,
            database=self.postgres_db,
        )


settings = Settings()

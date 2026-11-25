from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

JWT_SECRET_MIN_LENGTH = 32

# Width of knowledge_chunk.embedding. This is the ONLY place the dimension lives:
# migration 0002 and the ingest-time check both read it. Whatever EMBEDDING_MODEL
# produces must match; changing it means a migration plus re-embedding all Knowledge.
# 4096 = native output of nvidia/nemotron-3.5-embed-8b (measured by scripts/probe_models.py).
# Above pgvector's 2000-dim HNSW limit, which is fine: retrieval is an exact scan (ADR 0004).
EMBEDDING_DIM = 4096


class Settings(BaseSettings):
    """All values come from the environment (docker-compose supplies them).

    Each service only receives the variables it needs, so every field is
    optional here and is validated through `require()` when actually used.
    """

    model_config = SettingsConfigDict(extra="ignore")

    # Connection URL as app_user (subject to RLS). Used by FastAPI.
    database_url: str | None = None
    # Connection URL as migrator/owner. Used by Alembic and the seed only.
    migrator_database_url: str | None = None

    jwt_secret: str | None = None
    jwt_expire_minutes: int = 60

    # Model access goes through app/ai/models.py only (provider can be swapped there).
    nvidia_api_key: str | None = None
    llm_model: str | None = None
    embedding_model: str | None = None
    # Directory for the optional embedding cache (dev/eval). Unset = no caching.
    embedding_cache_dir: str | None = None

    seed_super_admin_email: str | None = None
    seed_super_admin_password: str | None = None
    seed_demo_admin_email: str | None = None
    seed_demo_admin_password: str | None = None

    @field_validator("jwt_secret")
    @classmethod
    def _jwt_secret_long_enough(cls, value: str | None) -> str | None:
        # Unset/empty passes here: services without JWT (migrate) do not need it,
        # and require() rejects it when it is actually used.
        if value and len(value) < JWT_SECRET_MIN_LENGTH:
            raise ValueError(f"JWT_SECRET minimal {JWT_SECRET_MIN_LENGTH} karakter")
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()


def require(value: str | None, name: str) -> str:
    if not value:
        raise RuntimeError(f"Environment variable {name} is required but not set")
    return value

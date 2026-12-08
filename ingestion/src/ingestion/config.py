from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=("../.env", ".env"), extra="ignore")

    database_url: str

    # Optional so that services and tests that do not embed can run without a key.
    voyage_api_key: str | None = None
    embedding_model: str = "voyage-4"
    embedding_dimensions: int = 1024
    # Lower it on a rate-limited account (the free tier allows 10K tokens per minute).
    embedding_batch_size: int = 64

    # Where the answer evaluation sends questions (the running NestJS API).
    api_url: str = "http://localhost:3001"


settings = Settings()

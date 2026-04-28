from functools import lru_cache
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Smart API Rate Limit Allocation System"
    redis_url: str = Field(default="redis://redis:6379/0", alias="REDIS_URL")
    cors_origins: str = Field(default="http://localhost:5173,http://127.0.0.1:5173", alias="CORS_ORIGINS")
    default_cpu_load: float = Field(default=0.25, ge=0.0, le=1.0)
    default_memory_load: float = Field(default=0.25, ge=0.0, le=1.0)
    high_load_threshold: float = Field(default=0.70, ge=0.0, le=1.0)
    burst_window_seconds: int = Field(default=10, ge=1)
    burst_threshold: int = Field(default=18, ge=1)
    metrics_ttl_seconds: int = Field(default=3600, ge=60)

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    @property
    def allowed_origins(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()

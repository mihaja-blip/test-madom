"""Application configuration settings."""

from functools import lru_cache
from typing import Any

from pydantic import PostgresDsn, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application
    APP_NAME: str = "MaDoM"
    APP_ENV: str = "development"
    DEBUG: bool = False
    SECRET_KEY: str
    API_V1_PREFIX: str = "/api/v1"

    # Server
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    WORKERS: int = 4

    # Database
    DATABASE_URL: str
    DATABASE_POOL_SIZE: int = 20
    DATABASE_MAX_OVERFLOW: int = 10

    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"
    REDIS_CACHE_DB: int = 1

    # Celery
    CELERY_BROKER_URL: str = "redis://localhost:6379/2"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/3"

    # JWT
    JWT_SECRET_KEY: str
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # Security
    BCRYPT_ROUNDS: int = 12
    PASSWORD_MIN_LENGTH: int = 12
    TOTP_ISSUER: str = "MaDoM"
    IP_WHITELIST_ENABLED: bool = True

    # CORS
    CORS_ORIGINS: list[str] = ["http://localhost:3000", "http://localhost:5173"]

    # Email
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM: str = ""
    SMTP_TLS: bool = True

    # SMS
    SMS_GATEWAY_URL: str = ""
    SMS_API_KEY: str = ""

    # Domain Settings
    DEFAULT_TLD: str = "mg"
    DOMAIN_MIN_LENGTH: int = 2
    DOMAIN_MAX_LENGTH: int = 63
    REGISTRATION_PERIOD_YEARS: int = 1
    MAX_REGISTRATION_YEARS: int = 10
    REDEMPTION_PERIOD_DAYS: int = 30
    PENDING_DELETE_DAYS: int = 5

    # WHOIS
    WHOIS_SERVER: str = "whois.nic.mg"
    WHOIS_PORT: int = 43

    # Zone Generation
    ZONE_OUTPUT_DIR: str = "/var/named/zones"
    ZONE_SERIAL_FORMAT: str = "YYYYMMDDNN"
    PRIMARY_NS: str = "ns1.nic.mg"
    SECONDARY_NS: str = "ns2.nic.mg"

    # Logging
    LOG_LEVEL: str = "INFO"
    LOG_FORMAT: str = "json"

    @property
    def is_development(self) -> bool:
        return self.APP_ENV == "development"

    @property
    def is_production(self) -> bool:
        return self.APP_ENV == "production"


@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()


settings = get_settings()

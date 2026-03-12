from __future__ import annotations

from functools import lru_cache

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""
    
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")
    
    aws_profile: str | None = Field(default=None, validation_alias=AliasChoices("AWS_PROFILE", "AWS_DEFAULT_PROFILE"))
    aws_region: str = Field(default="us-east-1", validation_alias=AliasChoices("AWS_REGION", "AWS_DEFAULT_REGION"))
    s3_endpoint_url: str | None = Field(default=None, validation_alias=AliasChoices("S3_ENDPOINT_URL"))
    s3_bucket: str = Field(default="santosh-ccda-fhir-csv", validation_alias=AliasChoices("S3_BUCKET"))
    
    
    #logging defaults to INFO level and text format
    app_log_level: str = Field(default="INFO", validation_alias=AliasChoices("APP_LOG_LEVEL", "LOG_LEVEL"))
    app_log_format: str = Field(default="text", validation_alias=AliasChoices("APP_LOG_FORMAT", "LOG_FORMAT"))
    app_logger_prefix: str = Field(default="src", validation_alias=AliasChoices("APP_LOGGER_PREFIX", "LOGGER_PREFIX"))
    
@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Get cached application settings, loading secrets from secret manager if available."""
    return Settings()
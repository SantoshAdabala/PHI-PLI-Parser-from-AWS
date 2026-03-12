"""AWS client factories with lazy session caching"""

from functools import lru_cache
from typing import TYPE_CHECKING

import boto3

from src.common.settings import get_settings

if TYPE_CHECKING:
    from mypy_boto3_s3 import S3Client


@lru_cache
def get_session(profile: str | None = None, region: str = "us-east-1") -> boto3.Session:
    """Cached boto3 session. Sessions are thread-safe and can be shared across clients."""
    return boto3.Session(profile_name=profile, region_name=region)

def _session() -> boto3.Session:
    """Get Session using current settings."""
    settings = get_settings()
    return get_session(profile=settings.aws_profile, region=settings.aws_region)

def get_s3_client() -> "S3Client":
    """Get S3 client with localstack endpoint if configured."""
    settings = get_settings()
    return _session().client("s3", endpoint_url=settings.s3_endpoint_url)
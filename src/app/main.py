from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI

from src.app.routes import parse
from src.common.logging import configure_logging
from src.common.settings import get_settings


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    settings = get_settings()
    configure_logging(
        level=settings.app_log_level,
        fmt=settings.app_log_format,
        logger_prefix=settings.app_logger_prefix,
    )
    yield


app = FastAPI(
    title="PLI / PII Parser",
    description="Parse and redact PII/PLI from JSON files stored in AWS S3",
    version="0.1.0",
    lifespan=lifespan,
)

app.include_router(parse.router)


@app.get("/health", tags=["health"])
def health() -> dict[str, str]:
    return {"status": "ok"}

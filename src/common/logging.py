from __future__ import annotations

import json
import logging
import sys
import logging.config
import os
import time
from typing import Any, ClassVar

_LOG_LEVELS: set[str] = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}

_LOG_FORMATS = {"text", "json"}
_configured = False


class JsonFormatter(logging.Formatter):
    """Minimal json formatter with UTC timestamp and log level."""

    converter = time.gmtime

    extrakeys: ClassVar[set[str]] = {"duration_seconds"}

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "ts": self.formatTime(record, datefmt="%Y-%m-%dT%H:%M:%S.%fZ"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        for k, v in record.__dict__.items():
            if k in self.extrakeys:
                payload[k] = v

        if record.exc_info:
            payload["exc_info"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False, default=str)


class TextFormatter(logging.Formatter):
    """Default text formatter with UTC timestamp and log level."""

    converter = time.gmtime

    def __init__(self) -> None:
        super().__init__(
            fmt="%(asctime)s %(levelname)s %(name)s: %(message)s",
            datefmt="%Y-%m-%dT%H:%M:%S.%fZ",
        )


def _get_env(key: str, default: str | None, valid: set[str]) -> str | None:
    value = os.environ.get(key, default)
    if value is None:
        return default
    value = value.strip()
    normalized = value.upper() if valid == _LOG_LEVELS else value.lower()
    return normalized if normalized in valid else default


def configure_logging(
    level: str | None = None,
    fmt: str | None = None,
    logger_prefix: str | None = None,
) -> None:
    """Configure application logging. Call once at starting point."""
    global _configured
    if _configured:
        return
    _configured = True

    level = level or _get_env("APP_LOG_LEVEL", "INFO", _LOG_LEVELS)
    fmt = fmt or _get_env("APP_LOG_FORMAT", "text", _LOG_FORMATS)
    logger_prefix = logger_prefix or os.environ.get("APP_LOGGER_PREFIX", "src").strip()

    config: dict[str, Any] = {
        "version": 1,
        "disable_existing_loggers": False,
        "formatters": {
            "json": {"()": JsonFormatter},
            "text": {"()": TextFormatter},
        },
        "handlers": {
            "console": {
                "class": "logging.StreamHandler",
                "stream": sys.stdout,
                "formatter": fmt,
            }
        },
        "root": {"level": level, "handlers": ["console"]},
        "loggers": {
            logger_prefix: {"level": level, "handlers": ["console"], "propagate": False},
            "pydantic": {"level": "WARNING"},
        },
    }
    logging.config.dictConfig(config)

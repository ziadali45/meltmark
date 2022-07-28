"""Structured logging via structlog: one JSON object per line on stderr,
so stdout stays clean for command payloads. The CLI configures it once
from --log-level / MELTMARK_LOG_LEVEL and logs command boundaries; the
audit table remains the durable record of who changed what."""

import logging
import sys
from typing import Any

import structlog

LOG_LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL")


def configure_logging(level: str) -> None:
    """Point structlog at stderr as JSON at the given level. Unknown levels
    fall back to WARNING rather than crashing the command."""
    candidate = getattr(logging, level.strip().upper(), None)
    numeric = candidate if isinstance(candidate, int) else logging.WARNING
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(numeric),
        logger_factory=structlog.PrintLoggerFactory(file=sys.stderr),
        cache_logger_on_first_use=False,
    )


def get_logger(name: str = "meltmark") -> Any:
    return structlog.get_logger(name)

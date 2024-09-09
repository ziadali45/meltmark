"""Structured logging via structlog and optional Sentry error tracking.

Logging is one JSON object per line on stderr, so stdout stays clean
for command payloads. The CLI configures it once from --log-level /
MELTMARK_LOG_LEVEL and logs command boundaries; the audit table
remains the durable record of who changed what.

Error tracking is off unless the operator sets MELTMARK_SENTRY_DSN.
With a DSN, unexpected exceptions (bugs, not typed domain errors) are
reported to that Sentry project; that is the tool's only network
egress, it carries the exception and stack trace, and no database
content is attached. Without a DSN nothing leaves the machine.
"""

import logging
import sys
from typing import Any

import sentry_sdk
import structlog

from meltmark import __version__

LOG_LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL")

__all__ = [
    "LOG_LEVELS",
    "capture_unexpected",
    "configure_error_tracking",
    "configure_logging",
    "get_logger",
]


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


def configure_error_tracking(dsn: str | None) -> bool:
    """Initialise Sentry when the operator supplied a DSN.

    Returns whether tracking is on. A blank DSN leaves the SDK
    uninitialised, so capture calls stay no-ops and the tool keeps
    its no-network default. Tracing stays off and no PII option is
    enabled: only the exception itself is reported.
    """
    if not dsn or not dsn.strip():
        return False
    sentry_sdk.init(
        dsn=dsn.strip(),
        release=f"meltmark@{__version__}",
        traces_sample_rate=0.0,
    )
    return True


def capture_unexpected(exc: BaseException) -> None:
    """Report an unexpected exception if tracking is on, then flush so
    the short-lived CLI process does not exit before delivery. A no-op
    when no DSN was configured."""
    if sentry_sdk.get_client().is_active():
        sentry_sdk.capture_exception(exc)
        sentry_sdk.flush(timeout=2.0)

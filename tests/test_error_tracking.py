"""Optional Sentry error tracking: off without a DSN (no network),
initialised from the operator's DSN with PII and tracing disabled,
and only unexpected exceptions are captured."""

from typing import Any

import pytest

from meltmark import __version__, observability


def test_blank_dsn_keeps_tracking_off(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[dict[str, Any]] = []
    monkeypatch.setattr(observability.sentry_sdk, "init", lambda **kw: calls.append(kw))
    assert observability.configure_error_tracking(None) is False
    assert observability.configure_error_tracking("") is False
    assert observability.configure_error_tracking("   ") is False
    assert calls == []


def test_dsn_initialises_sentry_without_pii(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[dict[str, Any]] = []
    monkeypatch.setattr(observability.sentry_sdk, "init", lambda **kw: calls.append(kw))
    dsn = "https://public@example.invalid/1"
    assert observability.configure_error_tracking(f"  {dsn}  ") is True
    assert calls == [
        {
            "dsn": dsn,
            "release": f"meltmark@{__version__}",
            "traces_sample_rate": 0.0,
            "send_default_pii": False,
        }
    ]


def test_capture_is_noop_when_inactive(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: list[BaseException] = []
    monkeypatch.setattr(
        observability.sentry_sdk, "capture_exception", lambda exc: captured.append(exc)
    )
    observability.capture_unexpected(ValueError("boom"))
    assert captured == []

import json
from pathlib import Path

import pytest

from cliutil import run
from meltmark.cli import main


def _log_lines(capsys: pytest.CaptureFixture[str]) -> list[dict]:
    return [
        json.loads(line) for line in capsys.readouterr().err.splitlines() if line.startswith("{")
    ]


def test_info_logging_is_json_on_stderr_only(db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--db", str(db), "--log-level", "INFO", "--json", "init"]) == 0
    captured = capsys.readouterr()
    # Stdout is exactly the payload; logs never pollute it.
    assert json.loads(captured.out)["schema_version"] >= 1
    events = [json.loads(line) for line in captured.err.splitlines()]
    assert [e["event"] for e in events] == ["command_started", "command_completed"]
    assert all(e["level"] == "info" and e["command"] == "init" for e in events)
    assert events[1]["exit_code"] == 0
    assert "timestamp" in events[0]


def test_default_level_suppresses_info_but_keeps_failures(
    db: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run(db, "init") == 0
    assert _log_lines(capsys) == []
    # A domain failure logs one warning with the error code.
    assert run(db, "alloy", "show", "NOPE") == 1
    events = _log_lines(capsys)
    assert [(e["event"], e["level"], e["error_code"]) for e in events] == [
        ("command_failed", "warning", "not_found")
    ]


def test_env_defaults(
    db: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("MELTMARK_DB", str(db))
    monkeypatch.setenv("MELTMARK_LOG_LEVEL", "info")
    monkeypatch.setenv("MELTMARK_ACTOR", "env-actor")
    assert main(["--json", "init"]) == 0
    events = _log_lines(capsys)
    assert events[0]["actor"] == "env-actor"

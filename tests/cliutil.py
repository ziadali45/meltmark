"""Shared CLI test drivers: run main() and decode its JSON payload."""

import json
from pathlib import Path

import pytest

from meltmark.cli import main


def run(db: Path, *argv: str) -> int:
    return main(["--db", str(db), *argv])


def run_json(db: Path, capsys: pytest.CaptureFixture[str], *argv: str) -> tuple[int, dict]:
    code = run(db, "--json", *argv)
    out = capsys.readouterr().out
    return code, json.loads(out) if out.strip() else {}

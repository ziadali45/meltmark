from pathlib import Path
from typing import Any

import pytest

from cliutil import actor_json, run_json


def act(db: Path, capsys: pytest.CaptureFixture[str], *argv: str) -> tuple[int, dict[str, Any]]:
    return actor_json(db, capsys, "sam", *argv)


def test_lab_cli_flow(melted_db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, payload = act(
        melted_db,
        capsys,
        "lab",
        "reading-add",
        "--code",
        "SR-1",
        "--heat",
        "H-1",
        "--kind",
        "final",
        "C=30000",
    )
    assert code == 1  # below the 3.20% carbon minimum
    assert payload["comparison"]["passed"] is False
    code, payload = run_json(melted_db, capsys, "lab", "status", "H-1")
    assert (code, payload["pour_blocked"]) == (1, True)
    code, payload = act(
        melted_db,
        capsys,
        "lab",
        "correction-plan",
        "--heat",
        "H-1",
        "--element",
        "C",
        "--grade",
        "90",
        "--recovery",
        "80",
    )
    assert code == 0 and payload["grams"] > 0
    code, payload = act(
        melted_db,
        capsys,
        "lab",
        "correction-record",
        "--code",
        "CA-1",
        "--heat",
        "H-1",
        "--element",
        "C",
        "--grade",
        "75",
        "--recovery",
        "85",
    )
    assert payload["element"] == "C"
    code, _ = act(
        melted_db,
        capsys,
        "lab",
        "reading-add",
        "--code",
        "SR-2",
        "--heat",
        "H-1",
        "--kind",
        "final",
        "C=34000",
    )
    assert code == 0
    code, payload = act(
        melted_db,
        capsys,
        "lab",
        "decide",
        "--code",
        "HD-1",
        "--heat",
        "H-1",
        "--decision",
        "released",
    )
    assert payload["decision"]["decision"] == "released"
    code, payload = run_json(melted_db, capsys, "lab", "status", "H-1")
    assert (code, payload["pour_blocked"]) == (0, False)
    code, payload = run_json(melted_db, capsys, "lab", "reading-list", "--heat", "H-1")
    assert len(payload["readings"]) == 2
    code, payload = run_json(melted_db, capsys, "lab", "certificate", "H-1")
    assert payload["final_reading"]["code"] == "SR-2"


def test_crew_cli_flow(db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, payload = act(
        db,
        capsys,
        "employee",
        "add",
        "--code",
        "EMP-1",
        "--name",
        "Pat Melter",
        "--role",
        "melter",
        "--rate-per-minute",
        "0.51",
    )
    assert payload["rate_cents_per_minute"] == 51
    code, payload = act(
        db,
        capsys,
        "employee",
        "certify",
        "EMP-1",
        "--skill",
        "pouring",
        "--level",
        "2",
        "--until",
        "2027-12-31",
    )
    assert payload["skills"][0]["skill"] == "pouring"
    code, payload = run_json(db, capsys, "employee", "show", "EMP-1")
    assert payload["code"] == "EMP-1"
    code, payload = run_json(db, capsys, "employee", "list", "--role", "melter")
    assert len(payload["employees"]) == 1
    code, payload = act(
        db,
        capsys,
        "shift",
        "add",
        "--code",
        "NIGHT",
        "--name",
        "Night",
        "--start",
        "22:00",
        "--end",
        "06:00",
    )
    assert (payload["duration_minutes"], payload["wraps_midnight"]) == (480, True)
    code, payload = run_json(db, capsys, "shift", "list")
    assert payload["shifts"][0]["code"] == "NIGHT"
    code, _ = act(
        db,
        capsys,
        "shift",
        "roster",
        "--code",
        "R-1",
        "--employee",
        "EMP-1",
        "--shift",
        "NIGHT",
        "--date",
        "2026-12-26",
    )
    assert code == 0
    code, payload = run_json(db, capsys, "shift", "roster-list", "--employee", "EMP-1")
    assert len(payload["roster"]) == 1
    code, payload = act(db, capsys, "employee", "set-status", "EMP-1", "inactive")
    assert payload["status"] == "inactive"

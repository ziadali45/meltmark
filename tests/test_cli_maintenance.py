from pathlib import Path

import pytest

from cliutil import actor_json, run_json, seed_furnace


def test_maintenance_cli(db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    seed_furnace(db, capsys)
    code, plan = actor_json(
        db,
        capsys,
        "sam",
        "plan-maint",
        "add",
        "--code",
        "PM-1",
        "--asset-kind",
        "furnace",
        "--asset",
        "F1",
        "--title",
        "Inspect",
        "--interval-days",
        "30",
        "--at",
        "2026-12-01T08:00:00+00:00",
    )
    assert code == 0
    assert plan["due"] is False
    code, generated = actor_json(
        db, capsys, "sam", "plan-maint", "generate", "--as-of", "2027-01-05T08:00:00+00:00"
    )
    assert code == 0
    assert generated["created"][0]["code"] == "PM-1-WO-1"
    code, listing = run_json(db, capsys, "work", "list", "--status", "open")
    assert code == 0
    assert [row["code"] for row in listing["work_orders"]] == ["PM-1-WO-1"]
    code, overdue = run_json(db, capsys, "work", "overdue", "--as-of", "2027-01-06T08:00:00+00:00")
    assert code == 0
    assert [row["code"] for row in overdue["overdue"]] == ["PM-1-WO-1"]

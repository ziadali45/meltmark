from pathlib import Path

import pytest

from cliutil import actor_json, run_json, seed_furnace


def test_meter_and_energy_cli(db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    seed_furnace(db, capsys)
    code, reading = actor_json(
        db,
        capsys,
        "sam",
        "meter",
        "add",
        "--asset-kind",
        "furnace",
        "--asset",
        "F1",
        "--reading-kwh",
        "1000.500",
    )
    assert code == 0
    assert reading["reading_milli_kwh"] == 1_000_500
    code, listing = run_json(db, capsys, "meter", "list", "--asset", "F1")
    assert code == 0
    assert len(listing["meter_readings"]) == 1
    code, report = run_json(db, capsys, "energy", "per-tonne")
    assert code == 0
    assert report["by_alloy"] == []
    code, allocation = run_json(db, capsys, "energy", "allocation")
    assert code == 0
    assert allocation["orders"] == []

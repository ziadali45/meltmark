from pathlib import Path

import pytest

from cliutil import actor_json, run_json


def test_sand_cli_flow(db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, payload = actor_json(
        db,
        capsys,
        "sam",
        "sand",
        "add",
        "--code",
        "SAND-1",
        "--name",
        "Green sand",
        "--kind",
        "green",
        "--moisture-min",
        "3.00",
        "--moisture-max",
        "4.00",
        "--permeability-min",
        "80",
        "--permeability-max",
        "140",
        "--green-strength-min",
        "90.0",
        "--green-strength-max",
        "140.0",
        "--clay-min",
        "8.00",
        "--clay-max",
        "12.00",
        "--cost-per-kg",
        "0.03",
    )
    assert code == 0
    assert payload["moisture_min_bp"] == 300
    assert payload["green_strength_max_dkpa"] == 1_400
    code, payload = actor_json(
        db,
        capsys,
        "sam",
        "sand",
        "event",
        "--code",
        "SE-1",
        "--batch",
        "SAND-1",
        "--kind",
        "prepare",
        "--mass-kg",
        "500",
    )
    assert code == 0
    assert payload["stock_g"] == 500_000
    code, payload = actor_json(
        db,
        capsys,
        "sam",
        "sand",
        "test-add",
        "--code",
        "ST-1",
        "--batch",
        "SAND-1",
        "--moisture",
        "4.60",
        "--permeability",
        "110",
        "--green-strength",
        "115.0",
        "--clay",
        "10.00",
    )
    assert code == 1
    assert payload["verdict"] == "out_of_spec"
    code, payload = run_json(db, capsys, "sand", "show", "SAND-1")
    assert code == 0
    assert payload["usable"] is False
    code, payload = run_json(db, capsys, "sand", "list", "--kind", "green")
    assert [b["code"] for b in payload["sand_batches"]] == ["SAND-1"]

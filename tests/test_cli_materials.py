from pathlib import Path

import pytest

from cliutil import actor_json, run, run_json


def test_material_cli_flow(db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, lot = actor_json(
        db,
        capsys,
        "sam",
        "material",
        "add",
        "--code",
        "SCR-1",
        "--kind",
        "scrap",
        "--supplier",
        "Yard",
        "--mass-kg",
        "250.5",
        "--cost-per-kg",
        "0.40",
        "--reorder-kg",
        "300",
        "--chemistry",
        "C=3.40",
    )
    assert code == 0
    assert lot["remaining_g"] == 250_500
    assert lot["chemistry"] == [{"element": "C", "bp": 340}]
    assert lot["low_stock"] is True
    code, listing = run_json(db, capsys, "material", "list", "--low")
    assert code == 0
    assert [r["code"] for r in listing["material_lots"]] == ["SCR-1"]
    code, report = run_json(db, capsys, "material", "report")
    assert code == 0
    assert report["total_value_cents"] == 10_020
    code, adjusted = actor_json(
        db,
        capsys,
        "sam",
        "material",
        "adjust",
        "SCR-1",
        "--delta-kg",
        "-0.5",
        "--reason",
        "stocktake",
    )
    assert code == 0
    assert adjusted["remaining_g"] == 250_000
    # Mutations without an actor are refused.
    assert run(db, "material", "adjust", "SCR-1", "--delta-kg", "1", "--reason", "x") == 2
    capsys.readouterr()

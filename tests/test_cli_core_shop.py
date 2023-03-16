import shlex
from pathlib import Path

import pytest

from cliutil import run_json


def _run(db: Path, capsys: pytest.CaptureFixture[str], command: str) -> tuple[int, dict]:
    return run_json(db, capsys, "--actor", "sam", *shlex.split(command))


def test_core_shop_cli_flow(db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, machine = _run(
        db,
        capsys,
        "core-shop machine-add --code CM-1 --name ColdBox --kind cold_box --capacity-per-hour 120",
    )
    assert code == 0
    assert machine["capacity_per_hour"] == 120
    code, recipe = _run(
        db,
        capsys,
        "core-shop recipe-add --code CR-1 --name ResinSand --binder-kind resin "
        "--binder-pct 1.80 --moisture-pct 0.40",
    )
    assert code == 0
    assert recipe["binder_bp"] == 180
    code, batch = _run(
        db,
        capsys,
        "core-shop produce --code CP-1 --part PH-100 --good 92 --scrap 8 "
        "--on 2026-12-20 --machine CM-1 --recipe CR-1 --sand-kg 40",
    )
    assert code == 0
    assert batch["yield_bp"] == 9_200
    code, classified = _run(
        db, capsys, "core-shop defect --code CD-1 --production CP-1 --reason broken --quantity 5"
    )
    assert code == 0
    assert classified["defect_quantity"] == 5
    code, report = run_json(db, capsys, "core-shop", "defects", "--part", "PH-100")
    assert code == 0
    assert report["unclassified_scrap"] == 3
    code, stock = run_json(db, capsys, "core-shop", "inventory")
    assert code == 0
    assert stock["inventory"][0]["on_hand"] == 92
    code, machines = run_json(db, capsys, "core-shop", "machines")
    assert code == 0
    assert machines["machines"][0]["production_batches"] == 1

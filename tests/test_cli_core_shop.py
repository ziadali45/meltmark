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


def test_core_shop_lists_and_reports_cli(db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, _machine = _run(
        db,
        capsys,
        "core-shop machine-add --code CM-1 --name ColdBox --kind cold_box --capacity-per-hour 120",
    )
    assert code == 0
    code, machine = _run(db, capsys, "core-shop machine-set-status CM-1 maintenance")
    assert code == 0
    assert machine["status"] == "maintenance"
    code, _back = _run(db, capsys, "core-shop machine-set-status CM-1 available")
    assert code == 0
    code, _recipe = _run(
        db,
        capsys,
        "core-shop recipe-add --code CR-1 --name ResinSand --binder-kind resin --binder-pct 1.80",
    )
    assert code == 0
    code, recipes = run_json(db, capsys, "core-shop", "recipes")
    assert code == 0
    assert recipes["recipes"][0]["code"] == "CR-1"
    code, _batch = _run(
        db,
        capsys,
        "core-shop produce --code CP-1 --part PH-100 --good 92 --scrap 8 "
        "--on 2026-12-20 --machine CM-1 --recipe CR-1 --sand-kg 40",
    )
    assert code == 0
    code, batch = run_json(db, capsys, "core-shop", "production", "CP-1")
    assert code == 0
    assert batch["code"] == "CP-1"
    code, listing = run_json(db, capsys, "core-shop", "production-list", "--part", "PH-100")
    assert code == 0
    assert listing["production"][0]["code"] == "CP-1"
    code, retired = _run(db, capsys, "core-shop recipe-retire CR-1")
    assert code == 0
    assert retired["status"] == "retired"
    code, capacity = run_json(db, capsys, "core-shop", "capacity", "--demand", "100")
    assert code == 0
    assert capacity["meets_demand"] is True
    code, demand = run_json(db, capsys, "core-shop", "demand")
    assert code == 0
    assert demand["parts"] == []
    code, trend = run_json(db, capsys, "core-shop", "trend")
    assert code == 0
    assert trend["months"][0]["month"] == "2026-12"


def test_core_shop_assembly_check_cli(poured_db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, check = _run(
        poured_db,
        capsys,
        "core-shop check --code AC-1 --mold M-1 --required 4 --found 3 "
        "--on 2026-12-20 --part PH-100",
    )
    assert code == 1
    assert check["verdict"] == "fail"
    code, checks = run_json(poured_db, capsys, "core-shop", "checks", "--verdict", "fail")
    assert code == 0
    assert checks["checks"][0]["code"] == "AC-1"

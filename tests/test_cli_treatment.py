from pathlib import Path

import pytest

from cliutil import run, run_json
from meltmark.store import Store
from seed import seed_treatment


@pytest.fixture()
def db(tmp_path: Path) -> Path:
    path = tmp_path / "cli.db"
    store = Store(path)
    seed_treatment(store)
    store.close()
    return path


def test_treatment_cli_flow(db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, payload = run_json(db, capsys, "treatment-unit", "list")
    assert code == 0
    assert [u["code"] for u in payload["treatment_units"]] == ["OVEN-1"]
    code, cycle = run_json(
        db,
        capsys,
        "--actor",
        "sam",
        "treatment",
        "schedule",
        "--code",
        "TC-1",
        "--unit",
        "OVEN-1",
        "--lot",
        "LOT-1",
        "--kind",
        "normalizing",
        "--start",
        "2026-12-26T08:00:00+00:00",
        "--end",
        "2026-12-26T12:00:00+00:00",
        "--peak-temp-c",
        "900",
        "--soak-minutes",
        "120",
        "--load-kg",
        "50",
    )
    assert (code, cycle["planned_minutes"], cycle["load_g"]) == (0, 240, 50_000)
    # Overlapping booking on the same unit is refused.
    assert (
        run(
            db,
            "--actor",
            "sam",
            "treatment",
            "schedule",
            "--code",
            "TC-2",
            "--unit",
            "OVEN-1",
            "--lot",
            "LOT-1",
            "--kind",
            "temper",
            "--start",
            "2026-12-26T11:00:00+00:00",
            "--end",
            "2026-12-26T13:00:00+00:00",
            "--peak-temp-c",
            "550",
            "--soak-minutes",
            "60",
            "--load-kg",
            "50",
        )
        == 1  # conflict
    )
    capsys.readouterr()
    code, cycle = run_json(
        db,
        capsys,
        "--actor",
        "lee",
        "treatment",
        "start",
        "TC-1",
        "--at",
        "2026-12-26T08:05:00+00:00",
    )
    assert (code, cycle["status"]) == (0, "running")
    code, cycle = run_json(
        db,
        capsys,
        "--actor",
        "lee",
        "treatment",
        "complete",
        "TC-1",
        "--hardness-hb",
        "210",
        "--at",
        "2026-12-26T11:35:00+00:00",
    )
    assert (code, cycle["status"]) == (0, "completed")
    code, cert = run_json(db, capsys, "treatment", "certificate", "TC-1")
    assert (code, cert["hardness_verdict"], cert["actual_minutes"]) == (0, "in_spec", 210)
    code, payload = run_json(db, capsys, "treatment", "list", "--status", "completed")
    assert [c["code"] for c in payload["cycles"]] == ["TC-1"]


def test_hardness_set_cli(db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, alloy = run_json(
        db,
        capsys,
        "--actor",
        "sam",
        "alloy",
        "hardness-set",
        "GJL250",
        "--min-hb",
        "190",
        "--max-hb",
        "230",
    )
    assert (code, alloy["hardness_min_hb"], alloy["hardness_max_hb"]) == (0, 190, 230)

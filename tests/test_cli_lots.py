from pathlib import Path

import pytest

from cliutil import run_json
from meltmark.store import Store
from seed import seed_poured_mold


@pytest.fixture()
def db(tmp_path: Path) -> Path:
    path = tmp_path / "cli.db"
    store = Store(path)
    seed_poured_mold(store)
    store.close()
    return path


def test_lot_cli_route(db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, lot = run_json(
        db,
        capsys,
        "--actor",
        "sam",
        "lot",
        "shakeout",
        "--code",
        "LOT-1",
        "--mold",
        "M-1",
        "--good",
        "3",
        "--scrap",
        "1",
        "--scrap-reason",
        "porosity",
    )
    assert (code, lot["current_step"], lot["scrap_bp"]) == (0, "cut_off", 2500)
    code, lot = run_json(db, capsys, "--actor", "lee", "lot", "step-start", "LOT-1", "cut_off")
    assert code == 0
    code, lot = run_json(
        db,
        capsys,
        "--actor",
        "lee",
        "lot",
        "step-complete",
        "LOT-1",
        "cut_off",
        "--duration-minutes",
        "40",
    )
    assert (code, lot["current_step"]) == (0, "grinding")
    code, lot = run_json(
        db,
        capsys,
        "--actor",
        "sam",
        "lot",
        "rework",
        "LOT-1",
        "--step",
        "cut_off",
        "--reason",
        "surface",
    )
    assert (code, lot["current_step"]) == (0, "cut_off")
    code, listing = run_json(db, capsys, "lot", "list", "--order", "ORD-1")
    assert [row["code"] for row in listing["lots"]] == ["LOT-1"]

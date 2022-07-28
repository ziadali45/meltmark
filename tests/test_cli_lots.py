from pathlib import Path

import pytest

from cliutil import run_json


def test_lot_cli_route(poured_db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    db = poured_db

    def j(*argv: str) -> tuple[int, dict]:
        return run_json(db, capsys, *argv)

    code, lot = j(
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
    code, lot = j("--actor", "lee", "lot", "step-start", "LOT-1", "cut_off")
    assert code == 0
    code, lot = j(
        "--actor", "lee", "lot", "step-complete", "LOT-1", "cut_off", "--duration-minutes", "40"
    )
    assert (code, lot["current_step"]) == (0, "grinding")
    code, lot = j(
        "--actor", "sam", "lot", "rework", "LOT-1", "--step", "cut_off", "--reason", "surface"
    )
    assert (code, lot["current_step"]) == (0, "cut_off")
    code, listing = j("lot", "list", "--order", "ORD-1")
    assert [row["code"] for row in listing["lots"]] == ["LOT-1"]

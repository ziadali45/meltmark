from pathlib import Path

import pytest

from cliutil import run, run_json


def test_report_cli(lot_db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    db = lot_db
    code, payload = run_json(db, capsys, "report", "yield-scrap")
    assert code == 0
    assert payload["by_alloy"][0]["good"] == 4
    code, payload = run_json(db, capsys, "report", "wip")
    steps = {s["step"]: s["lots"] for s in payload["steps"]}
    assert steps["cut_off"] == 1
    code, payload = run_json(db, capsys, "report", "utilisation")
    assert payload["ladles"][0]["pours"] == 1
    code, payload = run_json(db, capsys, "report", "trace", "--heat", "H-1")
    assert payload["heats"][0]["molds"][0]["lot"]["code"] == "LOT-1"
    # Trace needs exactly one selector.
    assert run(db, "report", "trace") == 2
    capsys.readouterr()
    assert run(db, "report", "trace", "--heat", "H-1", "--lot", "LOT-1") == 2

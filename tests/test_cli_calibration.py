"""Calibration CLI: instrument, record, impact and report flow."""

from pathlib import Path

import pytest

from cliutil import actor_command, run_json


def test_calibration_cli_flow(db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, instrument = actor_command(
        db,
        capsys,
        "calibration instrument-add --code PYRO-1 --name Pyrometer --kind pyrometer "
        "--tolerance 5 --interval-days 90 --unit C --location F1",
    )
    assert code == 0 and instrument["state"] == "never_calibrated"
    code, record = actor_command(
        db,
        capsys,
        "calibration record --code CAL-1 --instrument PYRO-1 --reference 1400 "
        "--as-found 1403 --calibrated-on 2026-10-01 --provider CalLab",
    )
    assert code == 0 and record["verdict"] == "pass"
    code, shown = run_json(db, capsys, "calibration", "instrument-show", "PYRO-1",
                           "--as-of", "2026-12-25")  # fmt: skip
    assert code == 0 and shown["state"] == "due_soon"
    code, failed = actor_command(
        db,
        capsys,
        "calibration record --code CAL-2 --instrument PYRO-1 --reference 1400 "
        "--as-found 1420 --calibrated-on 2026-12-24",
    )
    assert code == 1 and failed["verdict"] == "fail"
    code, impact = run_json(db, capsys, "calibration", "impact", "PYRO-1")
    assert code == 0 and impact["state"] == "quarantined"
    code, history = run_json(db, capsys, "calibration", "history", "PYRO-1")
    assert code == 0 and len(history["calibrations"]) == 2
    code, listing = run_json(db, capsys, "calibration", "instrument-list", "--kind", "pyrometer")
    assert code == 0 and listing["instruments"][0]["code"] == "PYRO-1"
    code, report = run_json(db, capsys, "calibration", "report", "--as-of", "2026-12-25")
    assert code == 0 and report["quarantined"] == ["PYRO-1"]
    code, retired = actor_command(db, capsys, "calibration instrument-set-status PYRO-1 retired")
    assert code == 0 and retired["status"] == "retired"

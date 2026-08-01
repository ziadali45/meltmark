"""Plant-services CLI: LEV, lubrication, bulk gas, degassing
and shell-room handlers with their exit-code verdicts."""

from pathlib import Path

import pytest

from cliutil import actor_command as _cmd


def test_lev_reading_and_report_cli(db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, hood = _cmd(
        db,
        capsys,
        "lev hood-create --code HOOD-1 --name Shakeout --kind capture "
        "--design-velocity-milli-ms 500",
    )
    assert code == 0
    assert hood["code"] == "HOOD-1"
    code, reading = _cmd(
        db,
        capsys,
        "lev reading-record --code RD-1 --hood HOOD-1 "
        "--face-velocity-milli-ms 300 --read-on 2027-01-10",
    )
    assert code == 1
    assert reading["latest_verdict"] == "fail"
    code, report = _cmd(db, capsys, "lev report --as-of 2027-01-20")
    assert code == 1
    assert report["failing_capture"]


def test_lubrication_complete_and_report_cli(db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, _point = _cmd(
        db,
        capsys,
        "lubrication point-create --code LP-1 --name Main-bearing "
        "--lubricant EP2 --kind grease --interval-days 30",
    )
    assert code == 0
    code, done = _cmd(
        db,
        capsys,
        "lubrication complete --code LV-1 --point LP-1 "
        "--quantity-ml 50 --condition dry --done-on 2027-01-10",
    )
    assert code == 1
    assert done["code"] == "LP-1"
    code, report = _cmd(db, capsys, "lubrication report --as-of 2027-01-20")
    assert code == 1
    assert report["abnormal_findings"]


def test_bulk_gas_event_and_report_cli(db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, _tank = _cmd(
        db,
        capsys,
        "bulk-gas tank-create --code TANK-1 --name Argon --gas argon "
        "--capacity-litres 1000 --reorder-litres 200",
    )
    assert code == 0
    code, tank = _cmd(
        db,
        capsys,
        "bulk-gas event-record --code GE-1 --tank TANK-1 "
        "--kind delivery --litres 150 --event-on 2027-01-10",
    )
    assert code == 1
    assert tank["below_reorder"] is True
    code, report = _cmd(db, capsys, "bulk-gas report")
    assert code == 1
    assert report["below_reorder"]


def test_degassing_treatment_and_report_cli(db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, _unit = _cmd(
        db,
        capsys,
        "degassing unit-create --code DEG-1 --name Rotor "
        "--kind rotary_impeller --hydrogen-limit-milli 150",
    )
    assert code == 0
    code, unit = _cmd(
        db,
        capsys,
        "degassing treatment-record --code TR-1 --degasser DEG-1 "
        "--minutes 12 --hydrogen-before-milli 300 "
        "--hydrogen-after-milli 220 --treated-on 2027-01-10",
    )
    assert code == 1
    assert unit["latest_verdict"] == "not_ready"
    code, report = _cmd(db, capsys, "degassing report")
    assert code == 1
    assert report["not_ready"]


def test_shell_room_report_cli(db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, _build = _cmd(
        db,
        capsys,
        "shell-room build-create --code SH-1 --part P-1 --target-layers 6 --started-on 2027-01-10",
    )
    assert code == 0
    code, report = _cmd(db, capsys, "shell-room report")
    assert code == 0
    assert report["scrapped"] == 0

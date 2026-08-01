"""Customer-facing CLI: consignment, surcharge, freight and
returnables handlers with their exit-code verdicts."""

from pathlib import Path

import pytest

from cliutil import actor_command as _cmd


def _customer(db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, _payload = _cmd(db, capsys, "customer add --code CUST-1 --name Acme")
    assert code == 0


def test_consignment_event_and_report_cli(db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _customer(db, capsys)
    code, _account = _cmd(
        db,
        capsys,
        "consignment account-create --code CONS-1 --customer CUST-1 --part P-1 --min-quantity 20",
    )
    assert code == 0
    code, account = _cmd(
        db,
        capsys,
        "consignment event-record --code CE-1 --account CONS-1 "
        "--kind delivery --quantity 10 --event-on 2027-01-10",
    )
    assert code == 1
    assert account["below_minimum"] is True
    code, report = _cmd(db, capsys, "consignment report")
    assert code == 1
    assert report["below_minimum"]


def test_surcharge_report_cli(db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, _index = _cmd(
        db,
        capsys,
        "surcharge index-create --code SUR-1 --name Copper --metal copper --base-cents-per-kg 800",
    )
    assert code == 0
    code, report = _cmd(db, capsys, "surcharge report")
    assert code == 1
    assert report["without_points"] == ["SUR-1"]


def test_freight_delivery_and_report_cli(db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, _carrier = _cmd(db, capsys, "freight carrier-create --code CAR-1 --name RoadCo")
    assert code == 0
    code, _booking = _cmd(
        db,
        capsys,
        "freight booking-create --code FB-1 --carrier CAR-1 "
        "--origin Plant --destination Acme --weight-kg 500 "
        "--quoted-cents 10000 --booked-on 2027-01-05 --promised-on 2027-01-10",
    )
    assert code == 0
    code, booking = _cmd(
        db,
        capsys,
        "freight delivery-record FB-1 --invoiced-cents 12000 --delivered-on 2027-01-13",
    )
    assert code == 1
    assert booking["invoice_variance_cents"] == 2000
    assert booking["late_days"] == 3
    code, report = _cmd(db, capsys, "freight report")
    assert code == 1
    assert report["over_invoiced"]


def test_returnables_report_cli(db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, _kind = _cmd(
        db,
        capsys,
        "returnables type-create --code RET-1 --kind stillage --deposit-cents 5000 --owned 10",
    )
    assert code == 0
    code, report = _cmd(db, capsys, "returnables report")
    assert code == 0
    assert report["lost"] == 0

"""Quality-group CLI: 8D, customer requirements and sample
trials through their full command flows."""

from pathlib import Path

import pytest

from cliutil import actor_command as _cmd


def _customer(db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, _payload = _cmd(db, capsys, "customer add --code CUST-1 --name Acme")
    assert code == 0


def test_eight_d_flow_cli(db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _customer(db, capsys)
    code, report = _cmd(
        db,
        capsys,
        "eight-d open --code 8D-1 --title Porosity-escape "
        "--customer CUST-1 --part P-1 --opened-on 2027-01-05 --due-on 2027-02-05",
    )
    assert code == 0
    assert report["code"] == "8D-1"
    code, shown = _cmd(db, capsys, "eight-d show 8D-1")
    assert code == 0
    assert shown["title"] == "Porosity-escape"
    code, _assigned = _cmd(
        db, capsys, "eight-d assign 8D-1 d1_team --owner sam --due-on 2027-01-12"
    )
    assert code == 0
    code, _done = _cmd(
        db,
        capsys,
        "eight-d complete 8D-1 d1_team --evidence Team-formed --completed-on 2027-01-10",
    )
    assert code == 0
    code, summary = _cmd(db, capsys, "eight-d report --as-of 2027-01-20")
    assert code == 0
    assert summary["overdue_disciplines"] == []


def test_csr_flow_cli(db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _customer(db, capsys)
    code, requirement = _cmd(
        db,
        capsys,
        "csr add --code CSR-1 --customer CUST-1 --category traceability "
        "--requirement Heat-traceability --review-due-on 2027-03-01",
    )
    assert code == 0
    assert requirement["code"] == "CSR-1"
    code, shown = _cmd(db, capsys, "csr show CSR-1")
    assert code == 0
    assert shown["category"] == "traceability"
    code, listing = _cmd(db, capsys, "csr list --customer CUST-1")
    assert code == 0
    assert [row["code"] for row in listing["requirements"]] == ["CSR-1"]
    code, advanced = _cmd(
        db,
        capsys,
        "csr advance CSR-1 implemented --implementation Barcode-scanning --reviewed-on 2027-01-15",
    )
    assert code == 0
    assert advanced["status"] == "implemented"
    code, report = _cmd(db, capsys, "csr report --as-of 2027-01-20")
    assert code == 0
    assert report["unimplemented"] == []


def test_trial_flow_cli(db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _customer(db, capsys)
    code, trial = _cmd(
        db,
        capsys,
        "trial add --code TRIAL-1 --customer CUST-1 --part P-1 "
        "--quantity 20 --planned-on 2027-01-10",
    )
    assert code == 0
    assert trial["code"] == "TRIAL-1"
    code, shown = _cmd(db, capsys, "trial show TRIAL-1")
    assert code == 0
    assert shown["part_number"] == "P-1"
    code, poured = _cmd(
        db, capsys, "trial pour TRIAL-1 --poured 20 --good 18 --poured-on 2027-01-12"
    )
    assert code == 0
    assert poured["quantity_good"] == 18
    code, submitted = _cmd(db, capsys, "trial submit TRIAL-1")
    assert code == 0
    assert submitted["status"] == "submitted"
    code, decided = _cmd(
        db,
        capsys,
        "trial decide TRIAL-1 approved --findings Dimensions-ok --decided-on 2027-01-20",
    )
    assert code == 0
    assert decided["status"] == "approved"
    code, report = _cmd(db, capsys, "trial report")
    assert code == 0
    assert report["approved_parts"] == ["P-1"]

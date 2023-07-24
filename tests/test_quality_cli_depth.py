"""CLI exit codes for the quality reports: a negative answer is
exit 1 with the payload still printed, never a silent success."""

from pathlib import Path

import pytest

from cliutil import actor_command


def test_audit_report_exit(db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, payload = actor_command(db, capsys, "internal-audit report --as-of 2026-12-25")
    assert code == 0
    assert payload["audits_total"] == 0
    actor_command(
        db, capsys,
        "internal-audit schedule --code IA-1 --area melting "
        "--title Melt --auditor lee --scheduled-on 2026-12-01",
    )  # fmt: skip
    code, payload = actor_command(db, capsys, "internal-audit report --as-of 2026-12-25")
    assert code == 1
    assert payload["scheduled_overdue"] == ["IA-1"]


def test_msa_analyse_exit(db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    actor_command(
        db, capsys,
        "msa study --code MSA-1 --instrument CAL-1 "
        "--characteristic bore --tolerance 0.200",
    )  # fmt: skip
    n = 0
    for operator in ("sam", "lee"):
        for part, base in (("P1", "50.000"), ("P2", "50.100")):
            for trial, value in ((1, base), (2, base)):
                n += 1
                actor_command(
                    db, capsys,
                    f"msa reading --code R-{n} --study MSA-1 --part {part} "
                    f"--operator {operator} --trial {trial} --reading {value}",
                )  # fmt: skip
    code, payload = actor_command(db, capsys, "msa analyse MSA-1")
    assert code == 0
    assert payload["verdict"] == "acceptable"


def test_ppap_disposition_exit(db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    actor_command(
        db, capsys,
        "ppap create --code PPAP-1 --part PH-100 --customer ACME --level 1",
    )  # fmt: skip
    actor_command(
        db, capsys,
        "ppap element --code E-1 --submission PPAP-1 "
        "--element part_submission_warrant --reference PSW-1",
    )  # fmt: skip
    code, _ = actor_command(db, capsys, "ppap submit PPAP-1")
    assert code == 0
    code, payload = actor_command(
        db, capsys,
        "ppap disposition PPAP-1 --verdict interim --by sqe "
        "--interim-until 2027-01-31",
    )  # fmt: skip
    assert code == 1
    assert payload["disposition"] == "interim"

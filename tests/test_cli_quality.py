"""CLI coverage for the quality-system command groups."""

from pathlib import Path

import pytest

from cliutil import actor_command


def test_packaging_cli(db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, payload = actor_command(
        db, capsys,
        "packaging spec-add --code PS-1 --part PH-100 --kind crate "
        "--units-per-pack 20 --customer ACME",
    )  # fmt: skip
    assert code == 0 and payload["code"] == "PS-1"
    code, _ = actor_command(
        db, capsys,
        "packaging pack --code PU-1 --spec PS-1 --quantity 20 "
        "--label-serial LBL-001",
    )  # fmt: skip
    assert code == 0
    code, payload = actor_command(
        db, capsys,
        "packaging label-check --code LC-1 --unit PU-1 --scanned-serial LBL-999",
    )  # fmt: skip
    assert code == 1 and payload["result"] == "mismatch"
    code, payload = actor_command(db, capsys, "packaging report")
    assert code == 1 and payload["label_mismatched"] == ["PU-1"]


def test_internal_audit_cli(db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, _ = actor_command(
        db, capsys,
        "internal-audit schedule --code IA-1 --area melting "
        "--title 'Melt shop' --auditor lee --scheduled-on 2026-12-20 "
        "--auditee sam",
    )  # fmt: skip
    assert code == 0
    code, payload = actor_command(
        db, capsys,
        "internal-audit finding --code F-1 --audit IA-1 --grade minor "
        "--description 'charge sheets unsigned' --action 'sign-off stamp' "
        "--owner sam --due-on 2027-01-15",
    )  # fmt: skip
    assert code == 0 and payload["status"] == "action_agreed"
    code, payload = actor_command(db, capsys, "internal-audit next --as-of 2026-12-25")
    assert code == 0
    assert payload["next_by_area"]["melting"]["code"] == "IA-1"


def test_msa_cli(db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, _ = actor_command(
        db, capsys,
        "msa study --code MSA-1 --instrument CAL-1 --characteristic bore "
        "--tolerance 0.200 --unit mm",
    )  # fmt: skip
    assert code == 0
    code, payload = actor_command(db, capsys, "msa report")
    assert code == 0 and payload["open_studies"] == ["MSA-1"]


def test_ppap_cli(db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, payload = actor_command(
        db, capsys,
        "ppap create --code PPAP-1 --part PH-100 --customer ACME --level 1",
    )  # fmt: skip
    assert code == 0
    assert payload["missing_elements"] == ["part_submission_warrant"]
    code, payload = actor_command(db, capsys, "ppap report --as-of 2026-12-25")
    assert code == 0 and payload["submissions_total"] == 1


def test_complaint_cli(db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, _ = actor_command(
        db, capsys,
        "complaint raise --code CC-1 --customer ACME --title porosity "
        "--severity critical --received-on 2026-12-20 "
        "--response-due-on 2026-12-22",
    )  # fmt: skip
    assert code == 0
    code, payload = actor_command(db, capsys, "complaint report --as-of 2026-12-25")
    assert code == 1 and payload["critical_open"] == ["CC-1"]
    code, payload = actor_command(
        db, capsys,
        "complaint advance CC-1 --step containment "
        "--evidence 'quarantined at customer'",
    )  # fmt: skip
    assert code == 0 and payload["status"] == "containment"


def test_review_cli(db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, payload = actor_command(db, capsys, "review management --as-of 2026-12-25")
    assert code == 1
    assert "internal_audit" in payload["areas_needing_action"]


def test_lpa_cli(db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, _ = actor_command(
        db, capsys,
        "lpa check --code LPA-1 --layer supervisor --area melting "
        "--auditor lee --checked-on 2026-12-24",
    )  # fmt: skip
    assert code == 0
    code, payload = actor_command(
        db, capsys,
        "lpa item --code I-1 --check LPA-1 "
        "--question 'charge dried?' --result conforming",
    )  # fmt: skip
    assert code == 0 and payload["conformance_bp"] == 10000
    code, payload = actor_command(db, capsys, "lpa report --as-of 2026-12-25")
    assert code == 1
    assert "executive" in payload["layers_without_recent_check"]

"""Supplier quality CLI: audit, approval, corrective, scorecard."""

from pathlib import Path

import pytest

from cliutil import actor_command, run_json


def test_supplier_quality_cli_flow(db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    actor_command(db, capsys, "supplier add --code SUP-1 --name 'Scrap Co'")
    code, audit = actor_command(
        db,
        capsys,
        "supplier-quality audit-add --code AUD-1 --supplier SUP-1 --score 86 "
        "--result pass --audited-on 2026-11-01 --auditor lee",
    )
    assert code == 0 and audit["score_bp"] == 8600
    code, approval = actor_command(
        db, capsys, "supplier-quality approve --code APR-1 --supplier SUP-1 --scope all"
    )
    assert code == 0 and approval["status"] == "approved"
    code, listing = run_json(db, capsys, "supplier-quality", "approved-list")
    assert code == 0 and listing["approved"][0]["supplier_code"] == "SUP-1"
    code, action = actor_command(
        db,
        capsys,
        "supplier-quality corrective-open --code CA-1 --supplier SUP-1 "
        "--title 'Wet scrap' --issue 'Moisture high' --owner lee",
    )
    assert code == 0 and action["status"] == "open"
    code, advanced = actor_command(
        db,
        capsys,
        "supplier-quality corrective-advance CA-1 containment --note 'Quarantined loads'",
    )
    assert code == 0 and advanced["containment"] == "Quarantined loads"
    code, shown = run_json(db, capsys, "supplier-quality", "corrective-show", "CA-1")
    assert code == 0 and shown["status"] == "containment"
    code, actions = run_json(db, capsys, "supplier-quality", "corrective-list")
    assert code == 0 and actions["corrective_actions"][0]["code"] == "CA-1"
    code, audits = run_json(db, capsys, "supplier-quality", "audit-list", "--supplier", "SUP-1")
    assert code == 0 and audits["audits"][0]["code"] == "AUD-1"
    code, card = run_json(db, capsys, "supplier-quality", "scorecard", "SUP-1")
    assert code == 0 and card["quality_bp"] == 8600
    code, report = run_json(db, capsys, "supplier-quality", "report", "--as-of", "2026-12-25")
    assert code == 0 and report["approved"] == ["SUP-1"]
    code, suspended = actor_command(
        db, capsys, "supplier-quality approval-set-status APR-1 suspended --reason 'audit'"
    )
    assert code == 0 and suspended["status"] == "suspended"

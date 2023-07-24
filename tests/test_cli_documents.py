"""Document CLI: draft, approve, link, use and report flow."""

from pathlib import Path

import pytest

from cliutil import actor_command, run_json


def test_document_cli_flow(db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, document = actor_command(
        db,
        capsys,
        "document add --code WI-1 --number WI-GRIND --revision A "
        "--title 'Grinding instruction' --kind work_instruction --owner sam",
    )
    assert code == 0 and document["status"] == "draft"
    code, approved = actor_command(
        db, capsys, "document approve WI-1 --approver lee --approval-code APR-1"
    )
    assert code == 0 and approved["status"] == "approved"
    code, current = run_json(db, capsys, "document", "current", "WI-GRIND")
    assert code == 0 and current["current"]["code"] == "WI-1"
    code, linked = actor_command(
        db,
        capsys,
        "document link --code LNK-1 --document WI-1 --link-kind route_step --link-ref grinding",
    )
    assert code == 0 and linked["links"][0]["link_ref"] == "grinding"
    code, found = run_json(db, capsys, "document", "for", "route_step", "grinding")
    assert code == 0 and found["documents"][0]["code"] == "WI-1"
    code, usage = actor_command(
        db, capsys, "document use --code USE-1 --document WI-1 --used-by lee --context 'lot 1'"
    )
    assert code == 0 and usage["used_by"] == "lee"
    code, shown = run_json(db, capsys, "document", "show", "WI-1")
    assert code == 0 and shown["approvals"][0]["approver"] == "lee"
    code, listing = run_json(db, capsys, "document", "list", "--status", "approved")
    assert code == 0 and listing["documents"][0]["code"] == "WI-1"
    code, report = run_json(db, capsys, "document", "report", "--as-of", "2026-12-25")
    assert code == 0 and report["approved"] == ["WI-1"]
    code, withdrawn = actor_command(db, capsys, "document withdraw WI-1")
    assert code == 0 and withdrawn["status"] == "obsolete"

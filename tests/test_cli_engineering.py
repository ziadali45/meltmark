"""Engineering CLI: revision and change flow end to end."""

from pathlib import Path

import pytest

from cliutil import actor_command, run_json


def test_engineering_cli_flow(db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, rev = actor_command(
        db, capsys, "engineering revision-add --code REV-A --part PH-100 --revision A"
    )
    assert code == 0 and rev["status"] == "draft"
    code, rev = actor_command(
        db, capsys, "engineering revision-activate REV-A --effective-from 2026-01-01"
    )
    assert code == 0 and rev["status"] == "active"
    code, current = run_json(db, capsys, "engineering", "revision-current", "PH-100")
    assert code == 0 and current["current"]["revision"] == "A"
    code, change = actor_command(
        db,
        capsys,
        "engineering change-add --code ECR-1 --title Bore --part PH-100 "
        "--to-revision B --reason drawing --requested-by sam",
    )
    assert code == 0 and change["status"] == "draft"
    code, impact = actor_command(
        db,
        capsys,
        "engineering impact-add --code IMP-1 --change ECR-1 --area tooling "
        "--detail rework --disposition rework --owner lee",
    )
    assert code == 0 and impact["area"] == "tooling"
    actor_command(db, capsys, "engineering change-transition ECR-1 submitted")
    code, change = actor_command(
        db,
        capsys,
        "engineering change-transition ECR-1 approved --approved-by lee "
        "--effective-from 2026-09-01",
    )
    assert code == 0 and change["status"] == "approved"
    code, report = run_json(db, capsys, "engineering", "impact-report", "ECR-1")
    assert code == 0 and report["impacts_open"] == 1
    actor_command(db, capsys, "engineering impact-complete IMP-1 --completed-by lee")
    code, change = actor_command(db, capsys, "engineering change-implement ECR-1")
    assert code == 0 and change["status"] == "implemented"
    code, listing = run_json(db, capsys, "engineering", "revision-list", "--part", "PH-100")
    assert code == 0
    assert {r["revision"]: r["status"] for r in listing["revisions"]} == {
        "A": "superseded",
        "B": "active",
    }
    code, report = run_json(db, capsys, "engineering", "report", "--as-of", "2026-12-25")
    assert code == 0 and report["changes_by_status"] == {"implemented": 1}
    code, shown = run_json(db, capsys, "engineering", "change-show", "ECR-1")
    assert code == 0 and shown["impacts"][0]["status"] == "done"
    code, changes = run_json(db, capsys, "engineering", "change-list", "--status", "implemented")
    assert code == 0 and [c["code"] for c in changes["changes"]] == ["ECR-1"]
    code, one = run_json(db, capsys, "engineering", "revision-show", "REV-A")
    assert code == 0 and one["status"] == "superseded"

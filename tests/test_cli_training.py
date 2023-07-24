"""Training CLI: course, record, requirement, matrix and plan."""

from pathlib import Path

import pytest

from cliutil import actor_command, run_json


def test_training_cli_flow(db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    actor_command(
        db, capsys, "employee add --code EMP-1 --name Lee --role fettler --rate-per-minute 0.50"
    )
    code, course = actor_command(
        db,
        capsys,
        "training course-add --code CRS-GRIND --title 'Grinding safety' "
        "--skill maintenance --validity-days 180 --provider SafeCo",
    )
    assert code == 0 and course["skill"] == "maintenance"
    code, record = actor_command(
        db,
        capsys,
        "training record --code TR-1 --employee EMP-1 --course CRS-GRIND "
        "--completed-on 2026-12-01 --score 92 --trainer sam",
    )
    assert code == 0 and record["expires_on"] == "2027-05-30"
    code, requirement = actor_command(
        db, capsys, "training require --code REQ-1 --operation grinding --course CRS-GRIND"
    )
    assert code == 0 and requirement["operation"] == "grinding"
    code, status = run_json(
        db, capsys, "training", "status", "EMP-1", "grinding", "--as-of", "2026-12-25"
    )
    assert code == 0 and status["competent"] is True
    code, matrix = run_json(db, capsys, "training", "matrix", "--as-of", "2026-12-25")
    assert code == 0 and matrix["competent_count_by_operation"] == {"grinding": 1}
    code, plan = run_json(db, capsys, "training", "plan", "--as-of", "2026-12-25")
    assert code == 0 and plan["due_count"] == 0
    code, courses = run_json(db, capsys, "training", "course-list", "--skill", "maintenance")
    assert code == 0 and courses["courses"][0]["code"] == "CRS-GRIND"
    code, requirements = run_json(db, capsys, "training", "requirements")
    assert code == 0 and requirements["requirements"][0]["code"] == "REQ-1"
    code, retired = actor_command(db, capsys, "training course-set-status CRS-GRIND retired")
    assert code == 0 and retired["status"] == "retired"

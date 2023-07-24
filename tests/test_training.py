"""Training and competency: expiry, requirements blocking sign-off,
matrix and training plan."""

import pytest

from meltmark import crew, training
from meltmark.errors import ConflictError
from meltmark.store import Store
from seed import ACTOR


def _employee(store: Store) -> None:
    crew.create_employee(store, ACTOR, "EMP-1", "Lee Fettler", "fettler", 50)


def test_course_and_training_record_expiry(foundry: Store) -> None:
    _employee(foundry)
    course = training.create_course(
        foundry, ACTOR, "CRS-GRIND", "Grinding safety", "maintenance", 365, "SafeCo"
    )
    assert course["status"] == "active"
    record = training.record_training(
        foundry, ACTOR, "TR-1", "EMP-1", "CRS-GRIND",
        completed_on="2026-01-15", score_bp=9200, trainer="sam",
    )  # fmt: skip
    assert record["expires_on"] == "2027-01-15" and record["result"] == "pass"
    failed = training.record_training(
        foundry, ACTOR, "TR-2", "EMP-1", "CRS-GRIND",
        completed_on="2026-02-01", result="fail",
    )  # fmt: skip
    assert failed["expires_on"] is None
    assert [c["code"] for c in training.list_courses(foundry, skill="maintenance")] == ["CRS-GRIND"]
    training.set_course_status(foundry, ACTOR, "CRS-GRIND", "retired")
    with pytest.raises(ConflictError, match="retired"):
        training.record_training(foundry, ACTOR, "TR-3", "EMP-1", "CRS-GRIND")


def test_competency_requirement_blocks_expired(foundry: Store) -> None:
    _employee(foundry)
    training.create_course(foundry, ACTOR, "CRS-GRIND", "Grinding safety", "maintenance", 180)
    training.require_course_for_operation(foundry, ACTOR, "REQ-1", "grinding", "CRS-GRIND")
    status = training.competency_status(foundry, "EMP-1", "grinding", "2026-12-25")
    assert status["competent"] is False
    assert status["checks"][0]["state"] == "never_taken"
    with pytest.raises(ConflictError, match="not competent for grinding"):
        training.require_competency(foundry, "EMP-1", "grinding", "2026-12-25")
    training.record_training(
        foundry, ACTOR, "TR-1", "EMP-1", "CRS-GRIND", completed_on="2026-01-01"
    )
    expired = training.competency_status(foundry, "EMP-1", "grinding", "2026-12-25")
    assert expired["checks"][0]["state"] == "expired" and expired["competent"] is False
    training.record_training(
        foundry, ACTOR, "TR-2", "EMP-1", "CRS-GRIND", completed_on="2026-12-01"
    )
    current = training.require_competency(foundry, "EMP-1", "grinding", "2026-12-25")
    assert current["competent"] is True
    # Operations without requirements never block.
    assert training.require_competency(foundry, "EMP-1", "coating")["checks"] == []


def test_matrix_and_training_plan(foundry: Store) -> None:
    _employee(foundry)
    crew.create_employee(foundry, ACTOR, "EMP-2", "Sam Grinder", "fettler", 50)
    training.create_course(foundry, ACTOR, "CRS-GRIND", "Grinding safety", "maintenance", 180)
    training.require_course_for_operation(foundry, ACTOR, "REQ-1", "grinding", "CRS-GRIND")
    training.record_training(
        foundry, ACTOR, "TR-1", "EMP-1", "CRS-GRIND", completed_on="2026-12-01"
    )
    matrix = training.competency_matrix(foundry, "2026-12-25")
    assert matrix["competent_count_by_operation"] == {"grinding": 1}
    assert matrix["operations_without_cover"] == []
    emp2 = next(r for r in matrix["employees"] if r["employee_code"] == "EMP-2")
    assert emp2["operations"]["grinding"]["gaps"] == ["CRS-GRIND:never_taken"]
    plan = training.training_plan(foundry, "2026-12-25", horizon_days=30)
    assert plan["due_count"] == 1 and plan["due"][0]["employee_code"] == "EMP-2"
    wide = training.training_plan(foundry, "2026-12-25", horizon_days=365)
    assert wide["due_count"] == 2  # EMP-1 expires within the year too

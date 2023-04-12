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

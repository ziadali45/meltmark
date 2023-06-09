"""MSA studies: creation and reading capture."""

import pytest

from meltmark import msa
from meltmark.errors import ValidationError
from meltmark.store import Store
from seed import ACTOR


def test_study_and_readings(foundry: Store) -> None:
    study = msa.create_study(
        foundry, ACTOR, "MSA-1", "CAL-1", "bore diameter", 200, unit="mm",
        studied_on="2026-12-20",
    )  # fmt: skip
    assert study["status"] == "open"
    assert study["readings"] == []
    reading = msa.record_reading(foundry, ACTOR, "R-1", "MSA-1", "P1", "sam", 1, 50_010)
    assert reading["reading_milli"] == 50_010
    assert len(msa.get_study(foundry, "MSA-1")["readings"]) == 1
    with pytest.raises(ValidationError, match="tolerance"):
        msa.create_study(foundry, ACTOR, "MSA-2", "CAL-1", "bore", 0)

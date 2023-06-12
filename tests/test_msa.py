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


def _fill(foundry: Store, spread: int) -> None:
    msa.create_study(foundry, ACTOR, "MSA-1", "CAL-1", "bore", 200, unit="mm")
    n = 0
    for operator in ("sam", "lee"):
        for part, base in (("P1", 50_000), ("P2", 50_100), ("P3", 49_900)):
            for trial in (1, 2):
                n += 1
                offset = spread if trial == 2 else 0
                msa.record_reading(
                    foundry, ACTOR, f"R-{n}", "MSA-1", part, operator, trial,
                    base + offset,
                )  # fmt: skip


def test_analyse_acceptable(foundry: Store) -> None:
    _fill(foundry, 2)
    result = msa.analyse_study(foundry, ACTOR, "MSA-1")
    assert result["verdict"] == "acceptable"
    assert result["analysis"]["operators"] == ["lee", "sam"]
    assert result["analysis"]["ndc"] >= 5
    report = msa.msa_report(foundry)
    assert report["by_verdict"]["acceptable"] == 1


def test_analyse_unacceptable(foundry: Store) -> None:
    _fill(foundry, 60)
    result = msa.analyse_study(foundry, ACTOR, "MSA-1")
    assert result["verdict"] == "unacceptable"
    assert msa.msa_report(foundry)["instruments_unacceptable"] == ["CAL-1"]

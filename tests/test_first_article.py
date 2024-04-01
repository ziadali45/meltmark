"""First-article inspection: verdicts computed, disposition rules,
coverage report, bundle round-trip."""

from pathlib import Path

import pytest

from meltmark import first_article, first_article_disposition
from meltmark.errors import ValidationError
from meltmark.store import Store
from seed import ACTOR, bundle_round_trip


def _fai(store: Store) -> None:
    first_article.create_fai(store, ACTOR, "FAI-1", "PH-100", "new_pattern")
    first_article.add_dimension(store, ACTOR, "FAI-1-D1", "FAI-1", "bore diameter", 50_000, 50)
    first_article.add_dimension(store, ACTOR, "FAI-1-D2", "FAI-1", "face width", 20_000, 100)


def test_verdicts_and_acceptance(foundry: Store) -> None:
    _fai(foundry)
    with pytest.raises(ValidationError, match="unmeasured"):
        first_article_disposition.dispose_fai(foundry, ACTOR, "FAI-1", "accepted", "sam")
    first_article.measure_dimension(foundry, ACTOR, "FAI-1-D1", 50_030)
    row = first_article.measure_dimension(foundry, ACTOR, "FAI-1-D2", 20_150)
    assert row["failed_count"] == 1
    with pytest.raises(ValidationError, match="block acceptance"):
        first_article_disposition.dispose_fai(foundry, ACTOR, "FAI-1", "accepted", "sam")
    with pytest.raises(ValidationError, match="deviation notes"):
        first_article_disposition.dispose_fai(foundry, ACTOR, "FAI-1", "conditional", "sam")
    row = first_article_disposition.dispose_fai(
        foundry,
        ACTOR,
        "FAI-1",
        "conditional",
        "sam",
        notes="face width +150um accepted by customer deviation DEV-7",
    )
    assert row["disposition"] == "conditional"


def test_report_coverage(foundry: Store) -> None:
    report = first_article_disposition.fai_report(foundry)
    assert report["ordered_parts_without_accepted_fai"] == ["PH-100"]
    _fai(foundry)
    first_article.measure_dimension(foundry, ACTOR, "FAI-1-D1", 50_000)
    first_article.measure_dimension(foundry, ACTOR, "FAI-1-D2", 20_000)
    first_article_disposition.dispose_fai(foundry, ACTOR, "FAI-1", "accepted", "sam")
    report = first_article_disposition.fai_report(foundry)
    assert report["ordered_parts_without_accepted_fai"] == []
    assert report["open"] == []


def test_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    _fai(foundry)
    first_article.measure_dimension(foundry, ACTOR, "FAI-1-D1", 49_980)
    fresh = bundle_round_trip(foundry, tmp_path)
    try:
        row = first_article.get_fai(fresh, "FAI-1")
        assert row["dimensions"][0]["measured_um"] == 49_980
        assert row["dimensions"][0]["verdict"] == "pass"
    finally:
        fresh.close()

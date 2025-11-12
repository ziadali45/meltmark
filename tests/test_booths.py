"""Paint booths: airflow verdict bands, filter-change cost,
failing and unmeasured reporting, bundle round-trip."""

from pathlib import Path

import pytest

from meltmark import booths
from meltmark.errors import ValidationError
from meltmark.store import Store
from seed import ACTOR, restored


def _booth(store: Store) -> None:
    booths.create_booth(store, ACTOR, "PB-1", "Paint booth 1")


def test_pass_verdict(foundry: Store) -> None:
    _booth(foundry)
    row = booths.record_reading(foundry, ACTOR, "R-1", "PB-1", 480, 180)
    assert row["latest_verdict"] == "pass"
    assert booths.report(foundry)["failing"] == []


def test_watch_verdict(foundry: Store) -> None:
    _booth(foundry)
    row = booths.record_reading(foundry, ACTOR, "R-1", "PB-1", 400, 280)
    assert row["latest_verdict"] == "watch"
    assert booths.report(foundry)["watch"] == ["PB-1"]


def test_fail_verdict(foundry: Store) -> None:
    _booth(foundry)
    row = booths.record_reading(foundry, ACTOR, "R-1", "PB-1", 300, 320)
    assert row["latest_verdict"] == "fail"
    assert booths.report(foundry)["failing"] == ["PB-1"]


def test_never_measured_reported(foundry: Store) -> None:
    _booth(foundry)
    assert booths.report(foundry)["never_measured"] == ["PB-1"]


def test_filter_change_cost(foundry: Store) -> None:
    _booth(foundry)
    booths.change_filter(foundry, ACTOR, "F-1", "PB-1", filter_kind="pleated", cost_cents=45000)
    row = booths.change_filter(foundry, ACTOR, "F-2", "PB-1", cost_cents=12000)
    assert row["filter_changes_count"] == 2
    assert row["filter_cost_cents"] == 57000
    assert booths.report(foundry)["filter_cost_cents"] == 57000


def test_negative_reading_refused(foundry: Store) -> None:
    _booth(foundry)
    with pytest.raises(ValidationError, match="must not be negative"):
        booths.record_reading(foundry, ACTOR, "R-1", "PB-1", -1, 100)


def test_booth_status_filter(foundry: Store) -> None:
    _booth(foundry)
    booths.set_booth_status(foundry, ACTOR, "PB-1", "maintenance")
    assert [b["code"] for b in booths.list_booths(foundry, "maintenance")] == ["PB-1"]
    assert booths.list_booths(foundry, "running") == []


def test_recovery_after_filter_change(foundry: Store) -> None:
    _booth(foundry)
    booths.record_reading(foundry, ACTOR, "R-1", "PB-1", 300, 320)
    booths.change_filter(foundry, ACTOR, "F-1", "PB-1", cost_cents=45000)
    row = booths.record_reading(foundry, ACTOR, "R-2", "PB-1", 490, 150)
    assert row["latest_verdict"] == "pass"
    assert booths.report(foundry)["failing"] == []


def test_booths_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    _booth(foundry)
    booths.record_reading(foundry, ACTOR, "R-1", "PB-1", 300, 320)
    booths.change_filter(foundry, ACTOR, "F-1", "PB-1", cost_cents=45000)
    with restored(foundry, tmp_path) as fresh:
        row = booths.get_booth(fresh, "PB-1")
        assert row["latest_verdict"] == "fail"
        assert row["filter_cost_cents"] == 45000

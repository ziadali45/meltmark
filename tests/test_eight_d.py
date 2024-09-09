"""8D: checklist created on open, evidence rule, closure rule,
overdue ageing, bundle round-trip."""

from pathlib import Path

import pytest

from meltmark import eight_d, eight_d_closure, specs
from meltmark.errors import ValidationError
from meltmark.store import Store
from seed import ACTOR, bundle_round_trip


def _report(store: Store) -> None:
    eight_d.open_report(
        store,
        ACTOR,
        "8D-1",
        "Porosity on PH-100",
        customer_code="ACME",
        part_number="PH-100",
        opened_on="2027-02-01",
        due_on="2027-03-01",
    )


def test_open_creates_disciplines(store: Store) -> None:
    _report(store)
    row = eight_d.get_report(store, "8D-1")
    assert len(row["disciplines"]) == 8
    assert row["complete_count"] == 0
    eight_d.assign_discipline(store, ACTOR, "8D-1", "d3_containment", "sam", due_on="2027-02-05")
    assert eight_d.get_report(store, "8D-1")["status"] == "in_progress"


def test_closure_needs_all_disciplines(store: Store) -> None:
    _report(store)
    with pytest.raises(ValidationError, match="incomplete"):
        eight_d_closure.close_report(store, ACTOR, "8D-1")
    with pytest.raises(ValidationError, match="evidence"):
        eight_d.complete_discipline(store, ACTOR, "8D-1", "d1_team", "  ")
    for discipline in specs.EIGHT_D_DISCIPLINES:
        eight_d.complete_discipline(store, ACTOR, "8D-1", discipline, f"{discipline} evidence")
    row = eight_d_closure.close_report(store, ACTOR, "8D-1", closed_on="2027-02-20")
    assert row["status"] == "closed"


def test_overdue_ageing(store: Store) -> None:
    _report(store)
    eight_d.assign_discipline(store, ACTOR, "8D-1", "d3_containment", "sam", due_on="2027-02-05")
    report = eight_d_closure.eight_d_report(store, as_of="2027-02-10")
    assert report["overdue_disciplines"] == ["8D-1:d3_containment"]
    assert report["open"][0]["age_days"] == 9


def test_bundle_round_trip(store: Store, tmp_path: Path) -> None:
    _report(store)
    eight_d.complete_discipline(store, ACTOR, "8D-1", "d1_team", "team formed")
    fresh = bundle_round_trip(store, tmp_path)
    try:
        row = eight_d.get_report(fresh, "8D-1")
        assert row["complete_count"] == 1
    finally:
        fresh.close()

"""Energy management: budgets judged against metered entries,
intensity per tonne of charge, and reviews that cannot close with
open actions."""

from pathlib import Path

import pytest

from meltmark import energy, energy_management, exporting, transfer
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store
from seed import ACTOR


def _consume(store: Store, milli_kwh: int, at: str) -> None:
    energy.record_energy(store, ACTOR, "heat", "H-1", milli_kwh, at=at)


def test_budget_variance_alerts(melted: Store) -> None:
    energy_management.set_budget(melted, ACTOR, "B-1", "furnace", "F1", "2027-01", 1_000_000)
    _consume(melted, 950_000, "2027-01-10T08:00:00+00:00")
    variance = energy_management.budget_variance(melted, "2027-01")
    line = variance["budgets"][0]
    assert line["actual_milli_kwh"] == 950_000
    assert line["utilisation_bp"] == 9_500
    assert line["alert"] == "warning"
    _consume(melted, 100_000, "2027-01-20T08:00:00+00:00")
    line = energy_management.budget_variance(melted, "2027-01")["budgets"][0]
    assert line["alert"] == "over_budget"
    assert line["variance_milli_kwh"] == 50_000


def test_budget_reset_updates_in_place(melted: Store) -> None:
    energy_management.set_budget(melted, ACTOR, "B-1", "furnace", "F1", "2027-01", 1_000_000)
    reset = energy_management.set_budget(
        melted, ACTOR, "B-2", "furnace", "F1", "2027-01", 2_000_000,
        target_milli_kwh_per_tonne=600_000,
    )  # fmt: skip
    assert reset["code"] == "B-2"
    assert len(energy_management.list_budgets(melted, period="2027-01")) == 1
    with pytest.raises(ValidationError):
        energy_management.set_budget(melted, ACTOR, "B-3", "furnace", "F1", "2027-13", 1)


def test_unbudgeted_consumption_is_listed(melted: Store) -> None:
    _consume(melted, 10_000, "2027-01-10T08:00:00+00:00")
    variance = energy_management.budget_variance(melted, "2027-01")
    assert variance["budgets"] == []
    assert variance["unbudgeted"][0]["asset_code"] == "F1"


def test_intensity_per_tonne(melted: Store) -> None:
    # Charge is 800 kg; 480 kWh over it is 600 kWh per tonne.
    _consume(melted, 480_000, "2027-01-10T08:00:00+00:00")
    _consume(melted, 0 + 1, "2027-01-11T08:00:00+00:00")
    trend = energy_management.intensity_trend(melted)
    assert trend["months"][0]["period"] == "2027-01"
    assert trend["months"][0]["charge_g"] == 800_000
    assert trend["months"][0]["milli_kwh_per_tonne"] == 480_001 * 1_000_000 // 800_000
    energy_management.set_budget(
        melted, ACTOR, "B-1", "furnace", "F1", "2027-01", 1_000_000,
        target_milli_kwh_per_tonne=500_000,
    )  # fmt: skip
    asset = energy_management.asset_intensity(melted, "2027-01")["assets"][0]
    assert asset["over_target"] is True


def test_review_actions_gate_closure(store: Store) -> None:
    energy_management.open_review(store, ACTOR, "ER-1", "2027-01", "energy lead",
                                  reviewed_on="2027-02-03", summary="January review")  # fmt: skip
    energy_management.add_action(store, ACTOR, "EA-1", "ER-1", "Insulate launder",
                                 owner="maintenance", due_on="2027-02-20",
                                 saving_milli_kwh=40_000)  # fmt: skip
    with pytest.raises(ConflictError, match="open actions"):
        energy_management.close_review(store, ACTOR, "ER-1")
    closed = energy_management.close_action(store, ACTOR, "EA-1", "done", "lagging fitted")
    assert closed["status"] == "done"
    review = energy_management.close_review(store, ACTOR, "ER-1")
    assert review["status"] == "closed"
    with pytest.raises(ConflictError):
        energy_management.add_action(store, ACTOR, "EA-2", "ER-1", "Too late")


def test_report_overdue_actions(store: Store) -> None:
    energy_management.open_review(store, ACTOR, "ER-1", "2027-01", "energy lead")
    energy_management.add_action(store, ACTOR, "EA-1", "ER-1", "Fix steam leak",
                                 owner="utilities", due_on="2027-02-01")  # fmt: skip
    report = energy_management.energy_report(store, "2027-01", as_of="2027-02-10")
    assert [a["code"] for a in report["overdue_actions"]] == ["EA-1"]
    assert report["open_reviews"] == ["ER-1"]


def test_bundle_round_trip(melted: Store, tmp_path: Path) -> None:
    energy_management.set_budget(melted, ACTOR, "B-1", "furnace", "F1", "2027-01", 1_000_000)
    energy_management.open_review(melted, ACTOR, "ER-1", "2027-01", "energy lead")
    energy_management.add_action(melted, ACTOR, "EA-1", "ER-1", "Insulate launder")
    bundle = exporting.export_bundle(melted)
    fresh = Store(tmp_path / "fresh.db")
    try:
        result = transfer.import_bundle(fresh, ACTOR, bundle)
        assert result["errors"] == []
        assert energy_management.get_budget(fresh, "B-1")["budget_milli_kwh"] == 1_000_000
        assert energy_management.get_review(fresh, "ER-1")["open_actions"] == 1
    finally:
        fresh.close()

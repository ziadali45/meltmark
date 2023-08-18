"""Cost of quality: four buckets in exact cents, voids keep history,
targets judge variance, and failure cost ranks by customer."""

from pathlib import Path

import pytest

from meltmark import exporting, quality_costs, transfer
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store
from seed import ACTOR


def _seed_month(store: Store) -> None:
    quality_costs.record_entry(store, ACTOR, "Q-1", "prevention", 120_000, "2027-01-05",
                               subcategory="training")  # fmt: skip
    quality_costs.record_entry(store, ACTOR, "Q-2", "appraisal", 80_000, "2027-01-09",
                               subcategory="inspection")  # fmt: skip
    quality_costs.record_entry(store, ACTOR, "Q-3", "internal_failure", 300_000, "2027-01-12",
                               subcategory="scrap", part_number="BRACKET-9")  # fmt: skip
    quality_costs.record_entry(store, ACTOR, "Q-4", "external_failure", 500_000, "2027-01-20",
                               subcategory="warranty", customer_code="ACME")  # fmt: skip


def test_entry_validation(store: Store) -> None:
    with pytest.raises(ValidationError):
        quality_costs.record_entry(store, ACTOR, "Q-1", "regret", 100, "2027-01-01")
    with pytest.raises(ValidationError):
        quality_costs.record_entry(store, ACTOR, "Q-1", "prevention", 0, "2027-01-01")
    with pytest.raises(ValidationError):
        quality_costs.record_entry(store, ACTOR, "Q-1", "prevention", 100, "2027-13-01")
    with pytest.raises(ValidationError):
        quality_costs.clean_period("2027-1")


def test_period_report_buckets_and_share(store: Store) -> None:
    _seed_month(store)
    report = quality_costs.period_report(store, "2027-01", sales_cents=10_000_000)
    assert report["total_cents"] == 1_000_000
    assert report["conformance_cents"] == 200_000
    assert report["nonconformance_cents"] == 800_000
    assert report["failure_share_bp"] == 8_000
    assert report["cost_of_quality_bp"] == 1_000
    buckets = {b["category"]: b for b in report["buckets"]}
    assert buckets["external_failure"]["amount_cents"] == 500_000
    assert buckets["prevention"]["conformance"] is True
    assert report["subcategories"][0]["subcategory"] == "warranty"


def test_targets_and_variance(store: Store) -> None:
    _seed_month(store)
    quality_costs.set_target(store, ACTOR, "T-1", "2027-01", "external_failure", 400_000)
    quality_costs.set_target(store, ACTOR, "T-2", "2027-01", "prevention", 150_000)
    report = quality_costs.period_report(store, "2027-01")
    assert report["over_target_buckets"] == ["external_failure"]
    buckets = {b["category"]: b for b in report["buckets"]}
    assert buckets["external_failure"]["variance_cents"] == 100_000
    assert buckets["appraisal"]["target_cents"] is None
    # Re-setting a target updates it in place under the new code.
    quality_costs.set_target(store, ACTOR, "T-3", "2027-01", "external_failure", 600_000)
    assert quality_costs.get_target(store, "2027-01", "external_failure")["code"] == "T-3"
    assert quality_costs.period_report(store, "2027-01")["over_target_buckets"] == []


def test_void_excludes_but_keeps_history(store: Store) -> None:
    _seed_month(store)
    voided = quality_costs.void_entry(store, ACTOR, "Q-4", "double-counted warranty claim")
    assert voided["status"] == "voided"
    assert quality_costs.period_report(store, "2027-01")["total_cents"] == 500_000
    assert [e["code"] for e in quality_costs.list_entries(store, status="voided")] == ["Q-4"]
    with pytest.raises(ConflictError):
        quality_costs.void_entry(store, ACTOR, "Q-4", "again")
    with pytest.raises(ValidationError):
        quality_costs.void_entry(store, ACTOR, "Q-3", " ")


def test_customer_report_ranks_failure(store: Store) -> None:
    _seed_month(store)
    quality_costs.record_entry(store, ACTOR, "Q-5", "external_failure", 900_000, "2027-01-22",
                               subcategory="returns", customer_code="BETA")  # fmt: skip
    report = quality_costs.customer_report(store, "2027-01")
    names = [c["customer_code"] for c in report["customers"]]
    assert names[0] == "BETA"
    assert report["customers"][0]["failure_cents"] == 900_000
    assert "(unnamed)" in names


def test_trend_oldest_first(store: Store) -> None:
    quality_costs.record_entry(store, ACTOR, "Q-1", "prevention", 100, "2027-02-01")
    quality_costs.record_entry(store, ACTOR, "Q-2", "internal_failure", 300, "2027-01-01")
    quality_costs.record_entry(store, ACTOR, "Q-3", "prevention", 200, "2027-03-01")
    series = quality_costs.trend(store, months=2)["months"]
    assert [m["period"] for m in series] == ["2027-02", "2027-03"]
    assert series[0]["conformance_cents"] == 100
    assert series[0]["nonconformance_cents"] == 0


def test_empty_period_report(store: Store) -> None:
    report = quality_costs.period_report(store, "2027-01")
    assert report["total_cents"] == 0
    assert report["failure_share_bp"] == 0
    assert report["cost_of_quality_bp"] is None


def test_bundle_round_trip(store: Store, tmp_path: Path) -> None:
    _seed_month(store)
    quality_costs.set_target(store, ACTOR, "T-1", "2027-01", "prevention", 150_000)
    bundle = exporting.export_bundle(store)
    fresh = Store(tmp_path / "fresh.db")
    try:
        result = transfer.import_bundle(fresh, ACTOR, bundle)
        assert result["errors"] == []
        assert quality_costs.period_report(fresh, "2027-01")["total_cents"] == 1_000_000
        assert quality_costs.get_target(fresh, "2027-01", "prevention")["target_cents"] == 150_000
    finally:
        fresh.close()

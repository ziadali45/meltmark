import pytest

from meltmark import core_inventory, core_shop, count_adjust, cycle_counts, materials, tooling
from meltmark.errors import ConflictError
from meltmark.store import Store
from seed import ACTOR, seed_foundry


def _stocked(store: Store) -> None:
    seed_foundry(store)
    materials.create_lot(
        store, ACTOR, "ML-1", "pig_iron", "Supplier", 500_000, cost_cents_per_kg=55
    )
    core_shop.record_production(store, ACTOR, "CP-1", "PH-100", 40, "2026-12-20")


def test_material_count_variance_adjustment_flow(store: Store) -> None:
    _stocked(store)
    session = cycle_counts.create_session(store, ACTOR, "CC-1", "material", "2026-12-21")
    assert session["line_count"] == 1
    assert session["lines"][0]["expected_qty"] == 500_000
    counted = count_adjust.record_count(store, "lee", "CC-1", "ML-1", 498_500)
    assert counted["status"] == "counting"
    assert counted["counted_by"] == "lee"
    assert counted["lines"][0]["status"] == "variance"
    assert counted["lines"][0]["variance"] == -1_500
    with pytest.raises(ConflictError, match="no investigation"):
        count_adjust.adjust_line(store, ACTOR, "CC-1", "ML-1", "pat")
    count_adjust.investigate(store, "lee", "CC-1", "ML-1", "spillage at bay 2")
    with pytest.raises(ConflictError, match="counter cannot approve"):
        count_adjust.adjust_line(store, ACTOR, "CC-1", "ML-1", "lee")
    adjusted = count_adjust.adjust_line(store, ACTOR, "CC-1", "ML-1", "pat")
    assert adjusted["lines"][0]["status"] == "adjusted"
    assert adjusted["lines"][0]["approved_by"] == "pat"
    assert materials.get_lot(store, "ML-1")["remaining_g"] == 498_500
    closed = count_adjust.close_session(store, ACTOR, "CC-1")
    assert closed["status"] == "closed"
    report = count_adjust.accuracy_report(store)
    assert report["counted_lines"] == 1
    assert report["accuracy_bp"] == 0


def test_core_and_tooling_counts(store: Store) -> None:
    _stocked(store)
    session = cycle_counts.create_session(store, ACTOR, "CC-2", "all", "2026-12-21")
    kinds = {(line["item_kind"], line["item_code"]) for line in session["lines"]}
    assert ("core_part", "PH-100") in kinds
    assert ("tooling", "PAT-1") in kinds
    assert ("material_lot", "ML-1") in kinds
    count_adjust.record_count(store, "lee", "CC-2", "PH-100", 37)
    count_adjust.investigate(store, "lee", "CC-2", "PH-100", "three broken cores")
    count_adjust.adjust_line(store, ACTOR, "CC-2", "PH-100", "pat")
    assert core_inventory.inventory_for_part(store, "PH-100")["on_hand"] == 37
    count_adjust.record_count(store, "lee", "CC-2", "PAT-1", 0)
    count_adjust.investigate(store, "lee", "CC-2", "PAT-1", "not on rack A3")
    count_adjust.adjust_line(store, ACTOR, "CC-2", "PAT-1", "pat")
    assert tooling.get_tooling(store, "PAT-1")["status"] == "maintenance"
    with pytest.raises(ConflictError, match="uncounted lines"):
        count_adjust.close_session(store, ACTOR, "CC-2")


def test_accept_variance_without_adjustment(store: Store) -> None:
    _stocked(store)
    cycle_counts.create_session(store, ACTOR, "CC-3", "material", "2026-12-21")
    count_adjust.record_count(store, "lee", "CC-3", "ML-1", 500_100)
    count_adjust.investigate(store, "lee", "CC-3", "ML-1", "scale drift confirmed")
    accepted = count_adjust.accept_line(store, ACTOR, "CC-3", "ML-1", "pat")
    assert accepted["lines"][0]["status"] == "accepted"
    assert materials.get_lot(store, "ML-1")["remaining_g"] == 500_000
    assert count_adjust.close_session(store, ACTOR, "CC-3")["status"] == "closed"
    sessions = cycle_counts.list_sessions(store, status="closed")
    assert [row["code"] for row in sessions] == ["CC-3"]

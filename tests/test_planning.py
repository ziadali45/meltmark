"""Production planning: charge profiles split by share, MRP explodes
open orders against stock, and unplanned orders are named."""

from pathlib import Path

import pytest

from meltmark import materials, planning
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store
from seed import ACTOR, bundle_round_trip


def _profile(store: Store) -> None:
    planning.set_profile(store, ACTOR, "CP-1", "PH-100", 20_000, yield_bp=8_000,
                         cores_per_casting=2)  # fmt: skip
    planning.set_profile_line(store, ACTOR, "CPL-1", "PH-100", "pig_iron", 6_000)
    planning.set_profile_line(store, ACTOR, "CPL-2", "PH-100", "scrap", 4_000)


def test_profile_shares_cannot_exceed_whole(foundry: Store) -> None:
    _profile(foundry)
    profile = planning.get_profile(foundry, "PH-100")
    assert profile["share_total_bp"] == 10_000
    with pytest.raises(ConflictError, match="over 10000"):
        planning.set_profile_line(foundry, ACTOR, "CPL-3", "PH-100", "returns", 500)
    with pytest.raises(ValidationError):
        planning.set_profile(foundry, ACTOR, "CP-2", "PH-200", 10_000, yield_bp=10_001)


def test_mrp_explodes_open_order(foundry: Store) -> None:
    # 40 castings x 20 kg charge at 80% yield = 1000 kg gross charge;
    # 60% pig iron, 40% scrap. Stock covers part of the pig iron.
    _profile(foundry)
    materials.create_lot(foundry, ACTOR, "LOT-PIG", "pig_iron", "Pig Co", 400_000,
                         reorder_g=100_000)  # fmt: skip
    run = planning.run_mrp(foundry, ACTOR, "MRP-1", horizon_days=30, as_of="2027-01-01")
    requirements = {r["item_code"]: r for r in run["requirements"]}
    assert requirements["pig_iron"]["required_qty"] == 600_000
    assert requirements["pig_iron"]["on_hand_qty"] == 400_000
    assert requirements["pig_iron"]["shortage_qty"] == 200_000
    assert requirements["pig_iron"]["suggested_qty"] == 300_000
    assert requirements["scrap"]["shortage_qty"] == 400_000
    assert requirements["PH-100"]["kind"] == "core"
    assert requirements["PH-100"]["required_qty"] == 80
    assert run["unplanned_orders"] == []


def test_unplanned_orders_are_named(foundry: Store) -> None:
    run = planning.run_mrp(foundry, ACTOR, "MRP-1", as_of="2027-01-01")
    assert run["unplanned_orders"] == ["ORD-1"]
    assert run["requirements"] == []


def test_firm_and_shortage_report(foundry: Store) -> None:
    _profile(foundry)
    assert planning.shortage_report(foundry)["run_code"] is None
    planning.run_mrp(foundry, ACTOR, "MRP-1", as_of="2027-01-01")
    firmed = planning.set_run_status(foundry, ACTOR, "MRP-1", "firmed")
    assert firmed["status"] == "firmed"
    with pytest.raises(ConflictError):
        planning.set_run_status(foundry, ACTOR, "MRP-1", "cancelled")
    report = planning.shortage_report(foundry)
    assert report["run_code"] == "MRP-1"
    assert {s["item_code"] for s in report["suggested_orders"]} == {"pig_iron", "scrap", "PH-100"}


def test_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    _profile(foundry)
    planning.run_mrp(foundry, ACTOR, "MRP-1", as_of="2027-01-01")
    fresh = bundle_round_trip(foundry, tmp_path)
    try:
        assert planning.get_profile(fresh, "PH-100")["share_total_bp"] == 10_000
        assert len(planning.get_run(fresh, "MRP-1")["requirements"]) == 3
    finally:
        fresh.close()


def test_lists_batch_profile_lines_and_run_requirements(foundry: Store) -> None:
    _profile(foundry)
    planning.set_profile(foundry, ACTOR, "CP-2", "PH-200", 10_000)
    planning.run_mrp(foundry, ACTOR, "MRP-1", as_of="2027-01-01")
    planning.run_mrp(foundry, ACTOR, "MRP-2", as_of="2027-01-02")
    profiles = {p["part_number"]: p for p in planning.list_profiles(foundry)}
    assert profiles["PH-100"]["share_total_bp"] == 10_000
    assert [line["material_kind"] for line in profiles["PH-100"]["lines"]] == [
        "pig_iron",
        "scrap",
    ]
    assert profiles["PH-200"]["lines"] == []
    runs = planning.list_runs(foundry)
    assert [run["code"] for run in runs] == ["MRP-2", "MRP-1"]
    assert all(run["requirements"] for run in runs)
    assert all(run["shortages"] for run in runs)

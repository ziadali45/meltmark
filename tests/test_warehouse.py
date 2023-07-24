"""Finished-goods warehouse: capacity ceilings, staging reservations,
ageing and capacity reporting."""

import pytest

from meltmark import warehouse
from meltmark.errors import ConflictError
from meltmark.store import Store
from seed import ACTOR


def test_bin_capacity_and_status(foundry: Store) -> None:
    bin_row = warehouse.create_bin(foundry, ACTOR, "A-01-1", 100, zone="A", aisle="01", level=1)
    assert bin_row["free_units"] == 100 and bin_row["utilisation_bp"] == 0
    warehouse.create_bin(foundry, ACTOR, "A-01-2", 50, zone="A", aisle="01", level=2)
    assert [b["code"] for b in warehouse.list_bins(foundry, zone="A")] == ["A-01-1", "A-01-2"]
    blocked = warehouse.set_bin_status(foundry, ACTOR, "A-01-2", "blocked")
    assert blocked["status"] == "blocked"
    assert warehouse.set_bin_status(foundry, ACTOR, "A-01-2", "retired")["status"] == "retired"
    with pytest.raises(ConflictError, match="retired"):
        warehouse.set_bin_status(foundry, ACTOR, "A-01-2", "active")


def test_putaway_capacity_and_movements(foundry: Store) -> None:
    warehouse.create_bin(foundry, ACTOR, "B-01", 10, zone="B")
    stock = warehouse.putaway(
        foundry, ACTOR, "FG-1", "PH-100", 8, "B-01", revision="b",
        unit_cost_cents=2500, received_on="2026-11-01",
    )  # fmt: skip
    assert stock["available_units"] == 8 and stock["value_cents"] == 20_000
    assert stock["revision"] == "B" and stock["movements"][0]["kind"] == "putaway"
    assert warehouse.get_bin(foundry, "B-01")["utilisation_bp"] == 8000
    with pytest.raises(ConflictError, match="do not fit"):
        warehouse.putaway(foundry, ACTOR, "FG-2", "PH-100", 3, "B-01")
    warehouse.create_bin(foundry, ACTOR, "B-02", 10)
    warehouse.set_bin_status(foundry, ACTOR, "B-02", "blocked")
    with pytest.raises(ConflictError, match="blocked"):
        warehouse.putaway(foundry, ACTOR, "FG-3", "PH-100", 1, "B-02")
    assert [s["code"] for s in warehouse.list_stock(foundry, part_number="PH-100")] == ["FG-1"]
    assert warehouse.list_stock(foundry, revision="A") == []


def test_move_pick_and_quarantine(foundry: Store) -> None:
    warehouse.create_bin(foundry, ACTOR, "B-01", 20)
    warehouse.create_bin(foundry, ACTOR, "B-02", 5)
    warehouse.putaway(foundry, ACTOR, "FG-1", "PH-100", 8, "B-01", received_on="2026-11-01")
    with pytest.raises(ConflictError, match="do not fit"):
        warehouse.move_stock(foundry, ACTOR, "FG-1", "B-02", "MOV-M1")
    warehouse.create_bin(foundry, ACTOR, "B-03", 20)
    moved = warehouse.move_stock(foundry, ACTOR, "FG-1", "B-03", "MOV-M2")
    assert moved["bin_code"] == "B-03" and moved["movements"][-1]["kind"] == "move"
    picked = warehouse.pick_stock(foundry, ACTOR, "FG-1", 3, "MOV-P1", "samples")
    assert picked["quantity"] == 5 and picked["available_units"] == 5
    with pytest.raises(ConflictError, match="available, not 6"):
        warehouse.pick_stock(foundry, ACTOR, "FG-1", 6, "MOV-P2")
    held = warehouse.set_stock_quarantine(foundry, ACTOR, "FG-1", True, "MOV-Q1")
    assert held["status"] == "quarantined"
    with pytest.raises(ConflictError, match="picking refused"):
        warehouse.pick_stock(foundry, ACTOR, "FG-1", 1, "MOV-P3")
    released = warehouse.set_stock_quarantine(foundry, ACTOR, "FG-1", False, "MOV-Q2")
    assert released["status"] == "available"
    depleted = warehouse.pick_stock(foundry, ACTOR, "FG-1", 5, "MOV-P4")
    assert depleted["status"] == "depleted" and depleted["quantity"] == 0


def test_staging_reserves_then_dispatches(foundry: Store) -> None:
    from meltmark import shipments

    warehouse.create_bin(foundry, ACTOR, "B-01", 50)
    warehouse.putaway(
        foundry, ACTOR, "FG-1", "PH-100", 20, "B-01", revision="B", received_on="2026-11-01"
    )
    shipments.create_shipment(foundry, ACTOR, "SH-1", "ACME")
    staging = warehouse.stage_for_shipment(foundry, ACTOR, "STG-1", "SH-1", "FG-1", 12)
    assert staging["status"] == "staged" and staging["bin_code"] == "B-01"
    stock = warehouse.get_stock(foundry, "FG-1")
    assert stock["quantity"] == 20 and stock["available_units"] == 8
    with pytest.raises(ConflictError, match="staged units"):
        warehouse.move_stock(foundry, ACTOR, "FG-1", "B-01", "MOV-X")
    with pytest.raises(ConflictError, match="available, not 9"):
        warehouse.stage_for_shipment(foundry, ACTOR, "STG-2", "SH-1", "FG-1", 9)
    dispatched = warehouse.dispatch_staging(foundry, ACTOR, "STG-1")
    assert dispatched["status"] == "dispatched" and dispatched["dispatched_at"]
    stock = warehouse.get_stock(foundry, "FG-1")
    assert stock["quantity"] == 8 and stock["available_units"] == 8
    assert stock["movements"][-1]["kind"] == "dispatch"
    warehouse.stage_for_shipment(foundry, ACTOR, "STG-3", "SH-1", "FG-1", 8)
    assert warehouse.cancel_staging(foundry, ACTOR, "STG-3")["status"] == "cancelled"
    assert warehouse.get_stock(foundry, "FG-1")["available_units"] == 8
    assert [s["code"] for s in warehouse.list_staging(foundry, shipment_code="SH-1")] == [
        "STG-1",
        "STG-3",
    ]


def test_ageing_and_capacity_report(foundry: Store) -> None:
    warehouse.create_bin(foundry, ACTOR, "A-01", 10, zone="A")
    warehouse.create_bin(foundry, ACTOR, "B-01", 100, zone="B")
    warehouse.putaway(
        foundry, ACTOR, "FG-OLD", "PH-100", 9, "A-01", revision="A",
        unit_cost_cents=1000, received_on="2026-08-01",
    )  # fmt: skip
    warehouse.putaway(
        foundry, ACTOR, "FG-NEW", "PH-100", 20, "B-01", revision="B",
        unit_cost_cents=1200, received_on="2026-12-20",
    )  # fmt: skip
    ageing = warehouse.stock_ageing(foundry, "2026-12-25")
    assert ageing["buckets"]["over-90"]["units"] == 9
    assert ageing["buckets"]["0-30"]["units"] == 20
    assert ageing["oldest"][0]["code"] == "FG-OLD"
    report = warehouse.warehouse_report(foundry, "2026-12-25")
    assert report["available_units"] == 29
    assert report["stock_value_cents"] == 9 * 1000 + 20 * 1200
    assert report["zones"]["A"]["utilisation_bp"] == 9000
    assert report["bins_near_full"] == ["A-01"]
    assert [(r["revision"], r["units"]) for r in report["by_part_revision"]] == [
        ("A", 9),
        ("B", 20),
    ]

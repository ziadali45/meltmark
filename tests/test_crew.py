from datetime import date

import pytest

from meltmark import crew, inspections, ladles, lots, pouring
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store
from seed import ACTOR, seed_inspection_plan


def make_employee(store: Store, code: str = "EMP-1", rate: int = 50) -> dict:
    return crew.create_employee(store, ACTOR, code, "Pat Melter", "melter", rate)


def test_employee_and_skill_certification(store: Store) -> None:
    employee = make_employee(store)
    assert employee["skills"] == []
    with pytest.raises(ConflictError, match="no pouring certification"):
        crew.require_skill(store, "EMP-1", "pouring")
    crew.certify_skill(store, ACTOR, "EMP-1", "pouring", level=1)
    with pytest.raises(ConflictError, match="below the required 2"):
        crew.require_skill(store, "EMP-1", "pouring")
    crew.certify_skill(store, ACTOR, "EMP-1", "pouring", level=2, certified_until="2026-12-31")
    assert crew.require_skill(store, "EMP-1", "pouring", on=date(2026, 12, 25))["code"] == "EMP-1"
    with pytest.raises(ConflictError, match="expired 2026-12-31"):
        crew.require_skill(store, "EMP-1", "pouring", on=date(2027, 1, 1))
    with pytest.raises(ValidationError, match=r"level must be 1\.\.3"):
        crew.certify_skill(store, ACTOR, "EMP-1", "melting", level=4)
    crew.set_employee_status(store, ACTOR, "EMP-1", "inactive")
    with pytest.raises(ConflictError, match="is inactive"):
        crew.require_skill(store, "EMP-1", "pouring", on=date(2026, 12, 25))
    assert [e["code"] for e in crew.list_employees(store, role="melter")] == ["EMP-1"]


def test_shifts_and_roster_overlap(store: Store) -> None:
    make_employee(store)
    day = crew.create_shift(store, ACTOR, "DAY", "Day shift", 360, 840)
    assert day["duration_minutes"] == 480
    assert day["wraps_midnight"] is False
    night = crew.create_shift(store, ACTOR, "NIGHT", "Night shift", 1_320, 360)
    assert night["duration_minutes"] == 480
    assert night["wraps_midnight"] is True
    crew.create_shift(store, ACTOR, "SWING", "Swing shift", 840, 1_320)
    crew.create_shift(store, ACTOR, "EARLY", "Early shift", 300, 500)
    crew.roster_employee(store, ACTOR, "R-1", "EMP-1", "DAY", "2026-12-26")
    with pytest.raises(ConflictError, match="overlapping EARLY"):
        crew.roster_employee(store, ACTOR, "R-2", "EMP-1", "EARLY", "2026-12-26")
    # Swing starts exactly when Day ends: no overlap.
    crew.roster_employee(store, ACTOR, "R-3", "EMP-1", "SWING", "2026-12-26")
    rows = crew.list_roster(store, work_date="2026-12-26")
    assert [r["shift_code"] for r in rows] == ["DAY", "SWING"]
    with pytest.raises(ValidationError, match="same minute"):
        crew.create_shift(store, ACTOR, "ZERO", "Zero", 100, 100)


def test_labour_booking_overtime_exact_cost(foundry: Store) -> None:
    make_employee(foundry, rate=51)
    first = crew.book_labour(foundry, ACTOR, "LB-1", "EMP-1", "heat", "H-1", 400, "2026-12-26")
    assert first["regular_minutes"] == 400
    assert first["overtime_minutes"] == 0
    assert first["cost_milli_cents"] == 400 * 51 * 1000
    second = crew.book_labour(foundry, ACTOR, "LB-2", "EMP-1", "order", "ORD-1", 200, "2026-12-26")
    # 80 regular minutes remain before the 480 threshold; 120 are overtime.
    assert second["regular_minutes"] == 80
    assert second["overtime_minutes"] == 120
    assert second["cost_milli_cents"] == (2 * 80 + 3 * 120) * 51 * 500
    cost = crew.labour_cost_for_order(foundry, "ORD-1")
    assert cost["minutes"] == 200
    assert cost["cost_milli_cents"] == second["cost_milli_cents"]
    report = crew.labour_report(foundry, "2026-12-26", "2026-12-26")
    assert report["total_minutes"] == 600
    assert report["total_overtime_minutes"] == 120
    with pytest.raises(ValidationError, match=r"1\.\.960"):
        crew.book_labour(foundry, ACTOR, "LB-3", "EMP-1", "heat", "H-1", 961, "2026-12-26")
    with pytest.raises(ValidationError, match="only applies to route_step"):
        crew.book_labour(
            foundry, ACTOR, "LB-4", "EMP-1", "heat", "H-1", 10, "2026-12-26", step="grinding"
        )


def test_route_step_booking_counts_toward_order(poured: Store) -> None:
    lots.shakeout_lot(poured, ACTOR, "LOT-1", "M-1", 4)
    make_employee(poured, rate=40)
    booking = crew.book_labour(
        poured, ACTOR, "LB-1", "EMP-1", "route_step", "LOT-1", 90, "2026-12-26", step="grinding"
    )
    assert booking["order_code"] == "ORD-1"
    assert booking["step"] == "grinding"
    assert crew.labour_cost_for_order(poured, "ORD-1")["minutes"] == 90
    assert [b["code"] for b in crew.list_bookings(poured, target_kind="route_step")] == ["LB-1"]


def test_skill_gated_signoff(melted: Store) -> None:
    make_employee(melted)
    ladles.create_ladle(melted, ACTOR, "L-1", "Ladle 1", 500_000, lining_limit=20)
    ladles.record_preheat(melted, ACTOR, "L-1", 900)
    with pytest.raises(ConflictError, match="no pouring certification"):
        pouring.start_pour(melted, ACTOR, "P-1", "H-1", "L-1", temp_c=1420, employee_code="EMP-1")
    crew.certify_skill(melted, ACTOR, "EMP-1", "pouring", level=3)
    pour = pouring.start_pour(
        melted, ACTOR, "P-1", "H-1", "L-1", temp_c=1420, employee_code="EMP-1"
    )
    assert pour["status"] == "open"
    audit = melted.rows("SELECT detail FROM audit WHERE entity = 'pour' AND action = 'start'")
    assert "signer=EMP-1" in audit[0]["detail"]


def test_inspection_signoff_records_employee(poured: Store) -> None:
    lots.shakeout_lot(poured, ACTOR, "LOT-1", "M-1", 4)
    seed_inspection_plan(poured)
    inspections.open_inspection(poured, ACTOR, "INSP-1", "LOT-1", "IP-1")
    inspections.record_result(poured, ACTOR, "INSP-1", "bore", measured_value=50_000)
    inspections.record_result(poured, ACTOR, "INSP-1", "hardness", measured_value=210)
    inspections.record_result(poured, ACTOR, "INSP-1", "crack test", verdict="pass")
    make_employee(poured, code="EMP-9")
    with pytest.raises(ConflictError, match="no inspection certification"):
        inspections.decide(poured, ACTOR, "INSP-1", "accepted", employee_code="EMP-9")
    crew.certify_skill(poured, ACTOR, "EMP-9", "inspection", level=2)
    decided = inspections.decide(poured, ACTOR, "INSP-1", "accepted", employee_code="EMP-9")
    assert decided["status"] == "accepted"
    assert decided["decided_by"] == "EMP-9"

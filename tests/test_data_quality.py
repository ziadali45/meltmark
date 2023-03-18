import pytest

from meltmark import (
    campaigns,
    count_schedules,
    data_quality,
    heats,
    materials,
    orders,
    pattern_shop,
    spc,
    tooling,
    tooling_life,
)
from meltmark.errors import ValidationError
from meltmark.store import Store
from seed import ACTOR, seed_foundry


def test_audit_flags_seeded_gaps(store: Store) -> None:
    seed_foundry(store)
    result = data_quality.audit(store)
    checks = {finding["check"] for finding in result["findings"]}
    # Seed tooling has no profiles and PH-100 has no standard cost yet.
    assert "pattern_without_profile" in checks
    assert "part_without_standard_cost" in checks
    assert result["checks_run"] == 14
    assert result["finding_count"] == len(result["findings"])
    pattern_shop.set_profile(store, ACTOR, "PAT-1", storage_location="Rack A3")
    pattern_shop.set_profile(store, ACTOR, "CB-1", storage_location="Rack B1")
    after = data_quality.audit(store, severity="info")
    remaining = {finding["check"] for finding in after["findings"]}
    assert "pattern_without_profile" not in remaining
    assert all(f["severity"] == "info" for f in after["findings"])


def test_audit_warnings_and_errors(store: Store) -> None:
    seed_foundry(store)
    tooling.set_status(store, ACTOR, "PAT-1", "maintenance")
    campaigns.start_campaign(store, ACTOR, "FC-1", "F1", "2026-12-01")
    spc.create_series(store, ACTOR, "SPC-X", "Empty series", "other")
    heats.transition(store, ACTOR, "H-1", "melted")
    result = data_quality.audit(store)
    by_check = {finding["check"]: finding for finding in result["findings"]}
    assert by_check["tooling_maintenance_without_repair"]["code"] == "PAT-1"
    assert by_check["active_campaign_without_lining_reading"]["code"] == "FC-1"
    assert by_check["spc_series_without_points"]["code"] == "SPC-X"
    assert by_check["spc_series_without_limits"]["code"] == "SPC-X"
    # Seeded heat carries charge lines, so no error is expected here.
    assert "melted_heat_without_charge" not in by_check
    assert result["by_severity"]["warning"] >= 2
    with pytest.raises(ValidationError, match="severity must be one of"):
        data_quality.audit(store, severity="fatal")
    catalogue = data_quality.check_names()
    assert len(catalogue) == 14
    names = {row["check"] for row in catalogue}
    assert {"order_past_due_open", "invoice_overdue_unpaid"} <= names
    assert {"material_lot_negative_remaining", "count_schedule_overdue"} <= names
    assert "tooling_life_exceeded" in names
    assert catalogue[0]["severity"] in ("error", "warning", "info")


def test_audit_flags_overdue_and_exceeded(store: Store) -> None:
    seed_foundry(store)
    orders.create_order(
        store,
        ACTOR,
        "ORD-LATE",
        "ACME",
        "GJL250",
        "PH-100",
        10,
        50_000,
        12_000,
        due_date="2020-01-01",
    )
    orders.transition(store, ACTOR, "ORD-LATE", "confirmed")
    count_schedules.create_schedule(store, ACTOR, "CS-LATE", "material", 30, "2020-01-01")
    pattern_shop.set_profile(store, ACTOR, "PAT-1", expected_castings=10)
    tooling_life.record_usage(store, ACTOR, "TU-LATE", "PAT-1", 10, "2026-12-01")
    result = data_quality.audit(store)
    by_check = {finding["check"]: finding for finding in result["findings"]}
    assert by_check["order_past_due_open"]["code"] == "ORD-LATE"
    assert by_check["order_past_due_open"]["detail"] == "2020-01-01"
    assert by_check["order_past_due_open"]["severity"] == "warning"
    assert by_check["count_schedule_overdue"]["code"] == "CS-LATE"
    assert by_check["count_schedule_overdue"]["detail"] == "2020-01-01"
    assert by_check["tooling_life_exceeded"]["code"] == "PAT-1"
    assert by_check["tooling_life_exceeded"]["detail"] == "10"
    warnings = data_quality.audit(store, severity="warning")
    warning_checks = {finding["check"] for finding in warnings["findings"]}
    assert "order_past_due_open" in warning_checks
    assert "count_schedule_overdue" in warning_checks
    assert "tooling_life_exceeded" in warning_checks
    assert all(f["severity"] == "warning" for f in warnings["findings"])


def test_audit_flags_negative_material_stock(store: Store) -> None:
    seed_foundry(store)
    materials.create_lot(store, ACTOR, "ML-NEG", "pig_iron", "Yard", 1_000, cost_cents_per_kg=55)
    clean = data_quality.audit(store, severity="error")
    assert "material_lot_negative_remaining" not in {
        finding["check"] for finding in clean["findings"]
    }
    # Simulate a corrupted balance the domain rules would never write.
    store.conn.execute("UPDATE material_lots SET remaining_g = -5 WHERE code = 'ML-NEG'")
    store.conn.commit()
    result = data_quality.audit(store, severity="error")
    by_check = {finding["check"]: finding for finding in result["findings"]}
    assert by_check["material_lot_negative_remaining"]["code"] == "ML-NEG"
    assert by_check["material_lot_negative_remaining"]["detail"] == "-5"
    assert by_check["material_lot_negative_remaining"]["severity"] == "error"
    assert result["by_severity"]["error"] >= 1


def test_audit_as_of_is_reproducible(store: Store) -> None:
    seed_foundry(store)
    orders.create_order(
        store,
        ACTOR,
        "ORD-DUE",
        "ACME",
        "GJL250",
        "PH-100",
        5,
        50_000,
        12_000,
        due_date="2026-06-01",
    )
    orders.transition(store, ACTOR, "ORD-DUE", "confirmed")
    before = data_quality.audit(store, severity="warning", as_of="2026-05-01")
    assert before["as_of"] == "2026-05-01"
    assert "order_past_due_open" not in {f["check"] for f in before["findings"]}
    after = data_quality.audit(store, severity="warning", as_of="2026-06-02")
    assert after["as_of"] == "2026-06-02"
    assert "order_past_due_open" in {f["check"] for f in after["findings"]}
    with pytest.raises(ValidationError, match="as of"):
        data_quality.audit(store, as_of="02/06/2026")

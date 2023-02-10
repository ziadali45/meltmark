import pytest

from meltmark import campaigns, data_quality, heats, pattern_shop, spc, tooling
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

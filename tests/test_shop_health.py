import pytest

from meltmark import campaigns, shop_health, spc, spc_stats
from meltmark.errors import ValidationError
from meltmark.store import Store
from seed import ACTOR, seed_foundry


def test_health_rollup_signals(store: Store) -> None:
    seed_foundry(store)
    campaigns.start_campaign(store, ACTOR, "FC-1", "F1", "2026-12-01", heat_limit=10)
    spc.create_series(store, ACTOR, "SPC-R", "Rising", "hardness", unit="HB")
    for index, value in enumerate((110, 210, 310, 410), start=1):
        stamp = f"2026-12-{index:02d}T09:00:00+00:00"
        spc_stats.record_point(store, ACTOR, f"PH-{index}", "SPC-R", value, stamp)
    result = shop_health.health(store, "2026-12-11")
    assert result["as_of"] == "2026-12-11"
    # PAT-1 and CB-1 were never inspected.
    assert result["signals"]["overdue_inspections"] == 2
    assert result["signals"]["tooling_decisions_due"] == 0
    assert result["signals"]["low_core_cover_parts"] == 0
    assert result["signals"]["sand_attention_batches"] == 0
    assert result["signals"]["repeat_count_offenders"] == 0
    assert result["signal_total"] == sum(result["signals"].values())
    assert result["active_campaigns"][0]["campaign_code"] == "FC-1"
    assert result["active_campaigns"][0]["furnace_code"] == "F1"
    assert result["top_spc_drift"]["series_code"] == "SPC-R"
    assert result["top_spc_drift"]["direction"] == "rising"
    assert "quality run" in result["sources"]
    with pytest.raises(ValidationError, match="as of"):
        shop_health.health(store, "11/12/2026")


def test_health_empty_shop(store: Store) -> None:
    result = shop_health.health(store, "2026-12-11")
    assert result["active_campaigns"] == []
    assert result["top_spc_drift"] is None
    assert result["signals"]["overdue_inspections"] == 0
    assert result["signal_total"] == sum(result["signals"].values())

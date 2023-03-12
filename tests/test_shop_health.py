import pytest

from meltmark import (
    campaigns,
    core_shop,
    pattern_shop,
    sand,
    shop_health,
    spc,
    spc_stats,
    tooling_life,
)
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


def test_health_sand_and_core_signals(store: Store) -> None:
    seed_foundry(store)
    ranges = {"moisture_bp": (300, 400), "permeability": (80, 140)}
    sand.create_batch(
        store,
        ACTOR,
        "SAND-9",
        "Green line",
        "green",
        green_strength_dkpa=(900, 1_400),
        clay_bp=(800, 1_200),
        **ranges,
    )
    core_shop.record_production(store, ACTOR, "CP-9", "PH-200", 10, "2026-12-20")
    result = shop_health.health(store, "2026-12-11")
    # Untested sand batch with no stock needs attention twice over.
    assert result["signals"]["sand_attention_batches"] == 1
    assert result["signals"]["low_sand_cover_batches"] == 1
    # Core stock never issued rates no cover, so no low-cover signal.
    assert result["signals"]["low_core_cover_parts"] == 0
    assert result["signals"]["overdue_inspections"] == 2
    assert result["signal_total"] >= 4
    assert "sand test-health" in result["sources"]
    assert "core-shop cover" in result["sources"]


def test_health_tooling_decision_signal(store: Store) -> None:
    seed_foundry(store)
    pattern_shop.set_profile(
        store, ACTOR, "PAT-1", purchase_cost_cents=10_000, expected_castings=1_000
    )
    tooling_life.record_usage(store, ACTOR, "TU-9", "PAT-1", 100, "2026-01-01")
    result = shop_health.health(store, "2026-01-11")
    # 900 castings left at 10/day is inside the 180-day horizon.
    assert result["signals"]["tooling_decisions_due"] == 1
    assert "pattern fleet-forecast" in result["sources"]
    early = shop_health.health(store, "2026-01-02")
    assert early["signals"]["tooling_decisions_due"] == 1


def test_health_empty_shop(store: Store) -> None:
    result = shop_health.health(store, "2026-12-11")
    assert result["active_campaigns"] == []
    assert result["top_spc_drift"] is None
    assert result["signals"]["overdue_inspections"] == 0
    assert result["signal_total"] == sum(result["signals"].values())
    assert result["signals"]["data_quality_errors"] == 0
    assert result["signals"]["data_quality_warnings"] == 0
    assert result["signals"]["repeat_count_offenders"] == 0
    assert result["signals"]["low_sand_cover_batches"] == 0
    assert len(result["sources"]) == 9
    assert result["sources"][0] == "pattern overdue-inspections"
    assert result["sources"][-1] == "spc drift-report"
    assert set(result["signals"]) == {
        "overdue_inspections",
        "tooling_decisions_due",
        "low_core_cover_parts",
        "sand_attention_batches",
        "low_sand_cover_batches",
        "repeat_count_offenders",
        "data_quality_errors",
        "data_quality_warnings",
    }

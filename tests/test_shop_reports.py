"""Shop-floor summary reports: utilisation, yield, pareto, health."""

from meltmark import (
    campaigns,
    core_inventory,
    core_shop,
    pattern_shop,
    shop_reports,
    tooling_life,
)
from meltmark.store import Store
from seed import ACTOR, seed_foundry


def _seed_shop(store: Store) -> None:
    seed_foundry(store)
    profile = {"storage_location": "Rack A", "expected_castings": 100}
    pattern_shop.set_profile(store, ACTOR, "PAT-1", **profile)
    tooling_life.record_usage(store, ACTOR, "USE-1", "PAT-1", 85, "2026-12-01")
    batch = core_shop.record_production(
        store, ACTOR, "CP-1", "BRACKET-1", 90, "2026-12-01", quantity_scrap=10
    )
    assert batch["quantity_good"] == 90
    core_inventory.record_defect(store, ACTOR, "CD-1", "CP-1", "broken", 6)
    core_inventory.record_defect(store, ACTOR, "CD-2", "CP-1", "gas", 4)
    campaigns.start_campaign(store, ACTOR, "CAMP-1", "F1", "2026-12-01", heat_limit=40)


def test_tooling_utilisation_life_share(store: Store) -> None:
    _seed_shop(store)
    report = shop_reports.tooling_utilisation(store)
    pat = next(t for t in report["tools"] if t["tooling_code"] == "PAT-1")
    assert pat["castings"] == 85
    assert pat["life_used_bp"] == 8500
    assert pat["remaining_castings"] == 15
    assert pat["storage_location"] == "Rack A"


def test_core_yield_and_defect_pareto(store: Store) -> None:
    _seed_shop(store)
    yields = shop_reports.core_yield(store)
    assert yields["good_total"] == 90
    assert yields["scrap_total"] == 10
    assert yields["yield_bp"] == 9000
    pareto = shop_reports.core_defect_pareto(store)
    assert pareto["total_defects"] == 10
    assert pareto["reasons"][0]["reason"] == "broken"
    assert pareto["reasons"][0]["share_bp"] == 6000
    assert pareto["reasons"][-1]["cumulative_bp"] == 10000


def test_campaign_health_and_summary(store: Store) -> None:
    _seed_shop(store)
    health = shop_reports.campaign_health(store)
    assert health["active_count"] == 1
    camp = health["campaigns"][0]
    assert camp["campaign_code"] == "CAMP-1"
    assert camp["heats_remaining"] == 40 - camp["heats_run"]
    summary = shop_reports.shop_summary(store)
    assert summary["tools_over_80pct_life"] == ["PAT-1"]
    assert summary["core_yield_bp"] == 9000
    assert summary["active_campaigns"] == 1

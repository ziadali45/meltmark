"""Tooling fleet costs: ranking, median, replacement shortlist,
unprofiled tools named, repair concentration by kind."""

from meltmark import pattern_shop, tooling, tooling_costs, tooling_life
from meltmark.store import Store
from seed import ACTOR


def _fleet(store: Store) -> None:
    tooling.create_tooling(store, ACTOR, "PAT-1", "pattern", "Housing pattern", cavities=4)
    tooling.create_tooling(store, ACTOR, "PAT-2", "pattern", "Cover pattern", cavities=2)
    tooling.create_tooling(store, ACTOR, "CB-1", "core_box", "Core box", cavities=2)
    # PAT-1: 100,000c over 10,000 expected = 10,000 milli-cents/casting.
    pattern_shop.set_profile(
        store, ACTOR, "PAT-1", purchase_cost_cents=100_000, expected_castings=10_000
    )
    # PAT-2: 50,000c over 10,000 expected = 5,000 milli-cents/casting.
    pattern_shop.set_profile(
        store, ACTOR, "PAT-2", purchase_cost_cents=50_000, expected_castings=10_000
    )
    tooling_life.record_usage(store, ACTOR, "U-1", "PAT-1", 9_000, "2027-01-10")
    tooling_life.record_usage(store, ACTOR, "U-2", "PAT-2", 1_000, "2027-01-10")


def test_fleet_ranking_and_replacement(store: Store) -> None:
    _fleet(store)
    fleet = tooling_costs.fleet_costs(store)
    assert [t["tooling_code"] for t in fleet["tools"]] == ["PAT-1", "PAT-2"]
    assert fleet["without_profile"] == ["CB-1"]
    assert fleet["tools"][0]["cost_per_casting_milli_cents"] == 10_000
    assert fleet["tools"][0]["life_used_bp"] == 9_000
    assert fleet["median_cost_per_casting_milli_cents"] == 7_500
    # PAT-1 is past 80% life and above the median cost.
    assert [t["tooling_code"] for t in fleet["replacement_candidates"]] == ["PAT-1"]
    assert fleet["total_castings"] == 10_000


def test_repair_burden_by_kind(store: Store) -> None:
    _fleet(store)
    pattern_shop.open_repair(
        store, ACTOR, "RP-1", "PAT-1", "weld crack", "2027-01-15", cost_cents=20_000
    )
    pattern_shop.finish_repair(store, ACTOR, "RP-1", "2027-01-20")
    burden = tooling_costs.repair_burden_by_kind(store)
    pattern_row = next(r for r in burden["by_kind"] if r["kind"] == "pattern")
    assert pattern_row["repair_cost_cents"] == 20_000
    assert pattern_row["share_bp"] == 10_000
    fleet = tooling_costs.fleet_costs(store)
    pat1 = next(t for t in fleet["tools"] if t["tooling_code"] == "PAT-1")
    assert pat1["repair_share_bp"] == 20_000 * 10_000 // 120_000
    assert pat1["cost_per_casting_milli_cents"] == 12_000
    assert [t["tooling_code"] for t in fleet["replacement_candidates"]] == ["PAT-1"]

import pytest

from meltmark import lots, production_reports, route
from meltmark.errors import ValidationError
from meltmark.store import Store
from seed import ACTOR, seed_poured_mold


def test_yield_scrap_by_alloy_and_period(store: Store) -> None:
    seed_poured_mold(store)
    lots.shakeout_lot(store, ACTOR, "LOT-1", "M-1", 3, 1, scrap_reason="porosity")
    report = production_reports.yield_scrap(store)
    assert report["since"] is None
    (row,) = report["by_alloy"]
    assert row["alloy_code"] == "GJL250"
    assert (row["lots"], row["good"], row["scrap"], row["scrap_bp"]) == (1, 3, 1, 2500)
    assert (row["good_g"], row["scrap_g"], row["poured_g"]) == (37_500, 12_500, 64_000)
    assert row["gating_riser_g"] == 14_000
    assert row["casting_yield_bp"] == 37_500 * 10_000 // 64_000
    # A period ending before the shakeout excludes the lot.
    past = production_reports.yield_scrap(store, until="2020-01-01T00:00:00+00:00")
    assert past["by_alloy"] == []
    with pytest.raises(ValidationError, match="since must be before until"):
        production_reports.yield_scrap(
            store, since="2026-01-02T00:00:00+00:00", until="2026-01-01T00:00:00+00:00"
        )
    with pytest.raises(ValidationError, match="timezone offset"):
        production_reports.yield_scrap(store, since="2026-01-01T00:00:00")


def test_wip_by_step_counts_current_step_only(store: Store) -> None:
    seed_poured_mold(store)
    lots.shakeout_lot(store, ACTOR, "LOT-1", "M-1", 4)
    steps = {s["step"]: s for s in production_reports.wip_by_step(store)["steps"]}
    assert (steps["cut_off"]["lots"], steps["cut_off"]["castings"]) == (1, 4)
    assert steps["grinding"]["lots"] == 0
    route.start_step(store, "lee", "LOT-1", "cut_off")
    route.complete_step(store, "lee", "LOT-1", "cut_off", duration_minutes=30)
    route.start_step(store, "lee", "LOT-1", "grinding")
    steps = {s["step"]: s for s in production_reports.wip_by_step(store)["steps"]}
    assert steps["cut_off"]["lots"] == 0
    assert (steps["grinding"]["lots"], steps["grinding"]["in_progress"]) == (1, 1)
    # Rework back to cut_off: still one lot, counted once at cut_off.
    route.complete_step(store, "lee", "LOT-1", "grinding", duration_minutes=20)
    route.rework_lot(store, ACTOR, "LOT-1", "cut_off", "surface")
    steps = {s["step"]: s for s in production_reports.wip_by_step(store)["steps"]}
    assert steps["cut_off"]["lots"] == 1
    assert sum(s["lots"] for s in steps.values()) == 1


def test_utilisation(store: Store) -> None:
    seed_poured_mold(store)
    report = production_reports.utilisation(store)
    (furnace,) = report["furnaces"]
    assert (furnace["code"], furnace["heats"], furnace["charge_g"]) == ("F1", 1, 800_000)
    (ladle,) = report["ladles"]
    assert (ladle["code"], ladle["pours"], ladle["molds_poured"]) == ("L-1", 1, 1)
    assert (ladle["poured_g"], ladle["leftover_g"]) == (64_000, 10_000)
    assert ladle["lining_bp"] == 1 * 10_000 // 20
    assert report["treatment_units"] == []

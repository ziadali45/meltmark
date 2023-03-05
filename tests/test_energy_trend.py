from meltmark import energy, energy_trend, heats
from meltmark.store import Store
from seed import ACTOR, seed_foundry


def _entries(store: Store) -> None:
    seed_foundry(store)
    heats.transition(store, ACTOR, "H-1", "melted")
    energy.record_energy(
        store,
        ACTOR,
        "heat",
        "H-1",
        400_000,
        price_cents_per_kwh=10,
        at="2026-12-10T08:00:00+00:00",
    )
    energy.record_energy(
        store,
        ACTOR,
        "heat",
        "H-1",
        200_000,
        price_cents_per_kwh=10,
        at="2027-01-10T08:00:00+00:00",
    )


def test_monthly_intensity_and_change(store: Store) -> None:
    _entries(store)
    result = energy_trend.monthly_intensity(store)
    assert result["month_count"] == 2
    december, january = result["months"]
    assert december["month"] == "2026-12"
    assert december["heats"] == 1
    assert december["charge_g"] == 800_000
    assert december["milli_kwh_per_tonne"] == 500_000
    assert december["cost_cents"] == 4_000
    assert december["intensity_note"] == "rated"
    assert january["month"] == "2027-01"
    assert january["milli_kwh_per_tonne"] == 250_000
    assert result["intensity_change_bp"] == -5_000


def test_asset_share(store: Store) -> None:
    _entries(store)
    result = energy_trend.asset_share(store)
    assert result["asset_count"] == 1
    assert result["total_milli_kwh"] == 600_000
    asset = result["assets"][0]
    assert asset["asset_kind"] == "furnace"
    assert asset["asset_code"] == "F1"
    assert asset["entries"] == 2
    assert asset["share_bp"] == 10_000
    assert asset["cost_cents"] == 6_000


def test_empty_trend_rates_nothing(store: Store) -> None:
    seed_foundry(store)
    monthly = energy_trend.monthly_intensity(store)
    assert monthly["months"] == []
    assert monthly["intensity_change_bp"] is None
    share = energy_trend.asset_share(store)
    assert share["assets"] == []
    assert share["total_milli_kwh"] == 0

"""Load profile: interval demand from cumulative meters,
peak, load factor, time-of-use shares, coincident peak."""

from meltmark import load_profile
from meltmark.store import Store


def _reading(store: Store, asset: str, milli_kwh: int, at: str) -> None:
    store.conn.execute(
        "INSERT INTO meter_readings (asset_kind, asset_code, reading_milli_kwh, "
        "recorded_at, actor, created_at) VALUES ('furnace', ?, ?, ?, 'sam', ?)",
        (asset, milli_kwh, at, at),
    )
    store.conn.commit()


def test_intervals_peak_and_load_factor(foundry: Store) -> None:
    _reading(foundry, "F1", 1_000_000, "2026-01-05T06:00:00+00:00")
    _reading(foundry, "F1", 1_300_000, "2026-01-05T07:00:00+00:00")
    _reading(foundry, "F1", 1_450_000, "2026-01-05T08:00:00+00:00")
    spans, backwards = load_profile.intervals(load_profile.meter_series(foundry)["F1"])
    assert backwards == 0
    assert [span["demand_milli_kw"] for span in spans] == [300_000, 150_000]
    peak = load_profile.peak_demand(spans)
    assert peak is not None
    assert peak["demand_milli_kw"] == 300_000
    assert peak["window"] == "day"
    assert load_profile.load_factor_bp(spans) == 7500
    shares = {row["window"]: row["share_bp"] for row in load_profile.window_shares(spans)}
    assert shares == {"night": 0, "day": 10_000, "evening": 0}


def test_backwards_reading_reported_not_netted(foundry: Store) -> None:
    _reading(foundry, "F1", 500_000, "2026-01-05T06:00:00+00:00")
    _reading(foundry, "F1", 400_000, "2026-01-05T07:00:00+00:00")
    _reading(foundry, "F1", 460_000, "2026-01-05T08:00:00+00:00")
    spans, backwards = load_profile.intervals(load_profile.meter_series(foundry)["F1"])
    assert backwards == 1
    assert [span["milli_kwh"] for span in spans] == [60_000]
    report = load_profile.report(foundry)
    assert report["backwards_readings"] == 1
    assert report["total_milli_kwh"] == 60_000


def test_coincident_peak_sums_overlapping_assets(foundry: Store) -> None:
    _reading(foundry, "F1", 0, "2026-01-05T06:00:00+00:00")
    _reading(foundry, "F1", 200_000, "2026-01-05T07:00:00+00:00")
    _reading(foundry, "F2", 0, "2026-01-05T06:30:00+00:00")
    _reading(foundry, "F2", 50_000, "2026-01-05T07:30:00+00:00")
    peak = load_profile.coincident_peak(foundry)
    assert peak is not None
    # F1 draws 200 kW across 06:00-07:00, F2 50 kW across
    # 06:30-07:30; together they peak at 250 kW from 06:30.
    assert peak["demand_milli_kw"] == 250_000
    report = load_profile.report(foundry, demand_cents_per_kw=1200)
    assert report["demand_charge_cents"] == 300_000
    assert load_profile.window_for_hour(3) == "night"
    assert load_profile.window_for_hour(18) == "evening"
    assert load_profile.window_for_hour(23) == "night"

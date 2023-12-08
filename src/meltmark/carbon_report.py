"""Monthly carbon report over recorded energy entries, priced at the
emission factor in force for each asset kind on the entry date."""

from typing import Any

from meltmark.store import Store
from meltmark.units import clean_period


def _factor_in_force(store: Store, asset_kind: str, day: str) -> int | None:
    row = store.one(
        "SELECT factor_g_per_kwh FROM emission_factors "
        "WHERE asset_kind = ? AND effective_from <= ? "
        "ORDER BY effective_from DESC LIMIT 1",
        (asset_kind, day),
    )
    return int(row["factor_g_per_kwh"]) if row else None


def period_report(store: Store, period: str) -> dict[str, Any]:
    """CO2 for a month: entries priced at dated factors, asset kinds
    without a factor named with their unpriced energy, intensity per
    good tonne poured, and the target verdict when one is set."""
    month = clean_period(period)
    entries = store.rows(
        "SELECT asset_kind, milli_kwh, substr(recorded_at, 1, 10) AS day "
        "FROM energy_entries WHERE substr(recorded_at, 1, 7) = ?",
        (month,),
    )
    by_kind: dict[str, dict[str, int]] = {}
    unpriced: dict[str, int] = {}
    for entry in entries:
        kind = entry["asset_kind"]
        factor = _factor_in_force(store, kind, entry["day"])
        if factor is None:
            unpriced[kind] = unpriced.get(kind, 0) + int(entry["milli_kwh"])
            continue
        bucket = by_kind.setdefault(kind, {"milli_kwh": 0, "co2_g": 0})
        bucket["milli_kwh"] += int(entry["milli_kwh"])
        bucket["co2_g"] += int(entry["milli_kwh"]) * factor // 1000
    total_co2_g = sum(bucket["co2_g"] for bucket in by_kind.values())
    poured = store.aggregate(
        "SELECT COALESCE(SUM(good_g), 0) AS good_g FROM heats "
        "WHERE status = 'poured' AND substr(created_at, 1, 7) = ?",
        (month,),
    )
    good_g = int(poured["good_g"])
    kg_per_tonne = total_co2_g * 1000 // good_g if good_g else None
    target_row = store.one(
        "SELECT target_kg_per_tonne FROM carbon_targets WHERE period = ?",
        (month,),
    )
    target = int(target_row["target_kg_per_tonne"]) if target_row else None
    return {
        "period": month,
        "by_asset_kind": [{"asset_kind": kind, **by_kind[kind]} for kind in sorted(by_kind)],
        "unpriced_asset_kinds": [
            {"asset_kind": kind, "milli_kwh": unpriced[kind]} for kind in sorted(unpriced)
        ],
        "total_co2_kg": total_co2_g // 1000,
        "good_tonnes_milli": good_g // 1000,
        "kg_per_tonne": kg_per_tonne,
        "target_kg_per_tonne": target,
        "over_target": (
            kg_per_tonne > target if kg_per_tonne is not None and target is not None else None
        ),
    }

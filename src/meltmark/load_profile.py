"""Load profile: what the electricity meters say about when
power is drawn, not just how much.

Meter readings are cumulative; consecutive readings give an
interval consumption and an average demand over that
interval. From those intervals come peak demand, load
factor, time-of-use shares and the demand charge exposure
of the peak half hour. A reading that goes backwards is a
meter exchange or a data error and is reported, never
silently treated as negative consumption."""

from itertools import pairwise
from typing import Any

from meltmark.store import Store
from meltmark.units import parse_moment

# Time-of-use windows by local hour: night, day, evening peak.
WINDOWS = (("night", 0, 6), ("day", 6, 17), ("evening", 17, 22), ("night", 22, 24))


def window_for_hour(hour: int) -> str:
    for name, start, end in WINDOWS:
        if start <= hour < end:
            return name
    return "night"


def meter_series(store: Store, asset_code: str | None = None) -> dict[str, list[dict[str, Any]]]:
    """Cumulative readings grouped by asset, oldest first."""
    clause = "WHERE asset_code = ?" if asset_code else ""
    params: tuple[Any, ...] = (asset_code,) if asset_code else ()
    rows = store.rows(
        "SELECT asset_kind, asset_code, reading_milli_kwh, recorded_at "
        f"FROM meter_readings {clause} ORDER BY asset_code, recorded_at, id",
        params,
    )
    series: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        series.setdefault(str(row["asset_code"]), []).append(row)
    return series


def intervals(readings: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], int]:
    """Consumption intervals between consecutive readings,
    plus the count of backwards readings excluded."""
    result: list[dict[str, Any]] = []
    backwards = 0
    for earlier, later in pairwise(readings):
        start = parse_moment(str(earlier["recorded_at"]), "recorded at")
        end = parse_moment(str(later["recorded_at"]), "recorded at")
        minutes = int((end - start).total_seconds()) // 60
        consumption = int(later["reading_milli_kwh"]) - int(earlier["reading_milli_kwh"])
        if consumption < 0:
            backwards += 1
            continue
        if minutes <= 0:
            continue
        result.append(
            {
                "start": start,
                "end": end,
                "minutes": minutes,
                "milli_kwh": consumption,
                "demand_milli_kw": consumption * 60 // minutes,
                "window": window_for_hour(start.hour),
            }
        )
    return result, backwards


def peak_demand(spans: list[dict[str, Any]]) -> dict[str, Any] | None:
    """The highest average demand interval, named by start."""
    if not spans:
        return None
    peak = max(spans, key=lambda span: int(span["demand_milli_kw"]))
    return {
        "demand_milli_kw": peak["demand_milli_kw"],
        "started_at": peak["start"].isoformat(),
        "minutes": peak["minutes"],
        "window": peak["window"],
    }


def load_factor_bp(spans: list[dict[str, Any]]) -> int | None:
    """Average demand over peak demand: how flat the load
    runs. None with no intervals or a zero peak."""
    if not spans:
        return None
    total_milli_kwh = sum(int(span["milli_kwh"]) for span in spans)
    total_minutes = sum(int(span["minutes"]) for span in spans)
    peak = max(int(span["demand_milli_kw"]) for span in spans)
    if total_minutes == 0 or peak == 0:
        return None
    average_milli_kw = total_milli_kwh * 60 // total_minutes
    return average_milli_kw * 10_000 // peak


def window_shares(spans: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Consumption share per time-of-use window."""
    totals: dict[str, int] = {}
    for span in spans:
        totals[str(span["window"])] = totals.get(str(span["window"]), 0) + int(span["milli_kwh"])
    grand = sum(totals.values())
    return [
        {
            "window": name,
            "milli_kwh": totals.get(name, 0),
            "share_bp": totals.get(name, 0) * 10_000 // grand if grand else None,
        }
        for name in ("night", "day", "evening")
    ]


def demand_charge_cents(peak_milli_kw: int, cents_per_kw: int) -> int:
    """Monthly demand charge exposure of a peak, priced per
    kilowatt of maximum demand."""
    return peak_milli_kw * cents_per_kw // 1000

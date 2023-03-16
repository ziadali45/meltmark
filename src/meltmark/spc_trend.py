"""SPC drift: is a series moving? First-half versus second-half mean,
least-squares slope per point, and recent-window mean against the
whole series, all exact Decimal at four places. Fewer than four
points rates nothing and says so.
"""

from decimal import Decimal
from typing import Any

from meltmark import spc, spc_stats
from meltmark.errors import ValidationError
from meltmark.store import Store

_QUANT = Decimal("0.0001")


def _mean(values: list[int]) -> Decimal:
    return sum((Decimal(value) for value in values), Decimal(0)) / Decimal(len(values))


def _slope(values: list[int]) -> Decimal:
    """Least-squares slope in milli-units per point, exact Decimal."""
    count = len(values)
    mean_x = Decimal(count - 1) / 2
    mean_y = _mean(values)
    numerator = sum(
        (
            (Decimal(index) - mean_x) * (Decimal(value) - mean_y)
            for index, value in enumerate(values)
        ),
        Decimal(0),
    )
    denominator = sum(((Decimal(index) - mean_x) ** 2 for index in range(count)), Decimal(0))
    return numerator / denominator if denominator else Decimal(0)


def drift(store: Store, series_code: str, recent: int = 5) -> dict[str, Any]:
    """Drift summary for one series in measured order. The shift is
    second-half mean minus first-half mean; direction names the sign
    only when the shift is at least one milli-unit."""
    if recent < 1:
        raise ValidationError(f"recent window must be at least 1, got {recent}")
    series = spc.get_series(store, series_code)
    points = spc_stats.list_points(store, series_code)
    values = [int(point["value_milli"]) for point in points]
    result: dict[str, Any] = {
        "series_code": series["code"],
        "kind": series["kind"],
        "status": series["status"],
        "points": len(values),
        "recent_window": recent,
    }
    if len(values) < 4:
        result["drift"] = "fewer than four points; no drift rated"
        return result
    half = len(values) // 2
    first_mean = _mean(values[:half])
    second_mean = _mean(values[half:])
    shift = second_mean - first_mean
    window = values[-recent:]
    result.update(
        {
            "first_half_mean_milli": str(first_mean.quantize(_QUANT)),
            "second_half_mean_milli": str(second_mean.quantize(_QUANT)),
            "shift_milli": str(shift.quantize(_QUANT)),
            "slope_milli_per_point": str(_slope(values).quantize(_QUANT)),
            "overall_mean_milli": str(_mean(values).quantize(_QUANT)),
            "recent_mean_milli": str(_mean(window).quantize(_QUANT)),
            "recent_points": len(window),
            "direction": ("rising" if shift >= 1 else "falling" if shift <= -1 else "flat"),
            "drift": "rated",
        }
    )
    return result


def drift_report(store: Store, kind: str | None = None) -> dict[str, Any]:
    """Drift for every active series, largest absolute shift first;
    unrated series sort last with their reason intact."""
    rows = [drift(store, str(row["code"])) for row in spc.list_series(store, kind=kind)]
    rows = [row for row in rows if row["status"] == "active"]

    def sort_key(row: dict[str, Any]) -> tuple[int, Decimal, str]:
        shift = row.get("shift_milli")
        magnitude = abs(Decimal(shift)) if shift is not None else Decimal(0)
        return (shift is None, -magnitude, str(row["series_code"]))

    rows.sort(key=sort_key)
    return {"kind": kind, "series": rows, "series_count": len(rows)}

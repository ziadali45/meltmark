"""Demand signal: what order intake actually looks like,
month by month, and how well a simple forecast tracks it.

Intake is bucketed by calendar month with silent months kept
as zeros, because a gap is information. Exponential smoothing
is scored against the naive last-value forecast with MAPE,
bias and a tracking signal, so planning can see whether the
smoothing earns its keep or merely lags the trend. All
arithmetic is integer; rates are basis points or milli-units."""

from typing import Any

from meltmark.errors import ValidationError
from meltmark.store import Store


def _month_index(month: str) -> int:
    year, _, number = month.partition("-")
    return int(year) * 12 + int(number) - 1


def _month_name(index: int) -> str:
    return f"{index // 12:04d}-{index % 12 + 1:02d}"


def monthly_series(
    store: Store,
    part_number: str | None = None,
    window: tuple[str, str] | None = None,
) -> list[dict[str, Any]]:
    """Ordered quantity per calendar month, zero-filled
    between the first and last intake month, or over an
    explicit window so parts share one calendar."""
    clause = "WHERE status != 'cancelled'"
    params: tuple[Any, ...] = ()
    if part_number is not None:
        clause += " AND part_number = ?"
        params = (part_number,)
    rows = store.rows(
        "SELECT substr(created_at, 1, 7) AS month, SUM(quantity) AS quantity, "
        f"COUNT(*) AS orders FROM orders {clause} GROUP BY month ORDER BY month",
        params,
    )
    if not rows and window is None:
        return []
    by_month = {str(row["month"]): row for row in rows}
    if window is not None:
        first, last = _month_index(window[0]), _month_index(window[1])
    else:
        first = _month_index(str(rows[0]["month"]))
        last = _month_index(str(rows[-1]["month"]))
    series = []
    for index in range(first, last + 1):
        month = _month_name(index)
        row = by_month.get(month)
        series.append(
            {
                "month": month,
                "quantity": int(row["quantity"]) if row else 0,
                "orders": int(row["orders"]) if row else 0,
            }
        )
    return series


def smooth(series: list[int], alpha_bp: int) -> list[int]:
    """Exponential smoothing in milli-units: each level blends
    the latest observation at alpha with the prior level."""
    if not 0 < alpha_bp <= 10_000:
        raise ValidationError("alpha must be between 1 and 10000 basis points")
    levels: list[int] = []
    level: int | None = None
    for value in series:
        observed = value * 1000
        level = (
            observed
            if level is None
            else (alpha_bp * observed + (10_000 - alpha_bp) * level) // 10_000
        )
        levels.append(level)
    return levels


def forecast_next(series: list[int], alpha_bp: int = 3000) -> int | None:
    """Next month's forecast in milli-units, or None with no
    history to smooth."""
    levels = smooth(series, alpha_bp)
    return levels[-1] if levels else None


def error_metrics(actual: list[int], forecast_milli: list[int]) -> dict[str, Any]:
    """MAPE, bias and tracking signal of one-step forecasts.
    MAPE skips zero-actual months; bias is signed so a
    forecast that always runs hot is visible as such."""
    pairs = list(zip(actual, forecast_milli, strict=True))
    scored = [(a, f) for a, f in pairs if a > 0]
    mape_bp = (
        sum(abs(a * 1000 - f) * 10_000 // (a * 1000) for a, f in scored) // len(scored)
        if scored
        else None
    )
    errors = [a * 1000 - f for a, f in pairs]
    bias_milli = sum(errors) // len(errors) if errors else None
    mean_absolute = sum(abs(error) for error in errors) // len(errors) if errors else 0
    tracking_milli = sum(errors) * 1000 // mean_absolute if mean_absolute else None
    return {
        "months_scored": len(scored),
        "mape_bp": mape_bp,
        "bias_milli": bias_milli,
        "tracking_signal_milli": tracking_milli,
    }


def backtest(series: list[int], alpha_bp: int = 3000) -> dict[str, Any]:
    """Score smoothing against the naive forecast over the
    same months: each month is forecast from the level at
    the end of the month before it."""
    if len(series) < 2:
        return {"months": len(series), "smoothing": None, "naive": None}
    levels = smooth(series, alpha_bp)
    actual = series[1:]
    smoothing = error_metrics(actual, levels[:-1])
    naive = error_metrics(actual, [value * 1000 for value in series[:-1]])
    return {"months": len(series), "alpha_bp": alpha_bp, "smoothing": smoothing, "naive": naive}


def seasonality(series: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Index per calendar month: average intake in that month
    against the overall monthly average, in basis points.
    Months never observed report a null index, not zero."""
    if not series:
        return []
    overall = sum(int(row["quantity"]) for row in series) * 1000 // len(series)
    buckets: dict[int, list[int]] = {}
    for row in series:
        buckets.setdefault(int(str(row["month"])[5:7]), []).append(int(row["quantity"]))
    result = []
    for month in range(1, 13):
        values = buckets.get(month, [])
        average = sum(values) * 1000 // len(values) if values else None
        result.append(
            {
                "month": month,
                "average_milli": average,
                "index_bp": average * 10_000 // overall
                if average is not None and overall
                else None,
                "years_observed": len(values),
            }
        )
    return result


def variability_bp(series: list[int]) -> int | None:
    """Coefficient of variation in basis points, integer
    arithmetic throughout; None for an empty or all-zero
    series where the ratio is meaningless."""
    if not series:
        return None
    mean_milli = sum(series) * 1000 // len(series)
    if mean_milli == 0:
        return None
    variance = sum((value * 1000 - mean_milli) ** 2 for value in series) // len(series)
    deviation_milli = int(variance**0.5)
    return deviation_milli * 10_000 // mean_milli


def xyz_class(series: list[int]) -> str:
    """XYZ demand class: X steady, Y variable, Z erratic or
    intermittent. Zero months push a part toward Z because
    planning cannot smooth what arrives in lumps."""
    variation = variability_bp(series)
    if variation is None:
        return "Z"
    zero_share_bp = series.count(0) * 10_000 // len(series) if series else 10_000
    if variation <= 3000 and zero_share_bp <= 1000:
        return "X"
    if variation <= 7000 and zero_share_bp <= 4000:
        return "Y"
    return "Z"


def part_profiles(store: Store) -> list[dict[str, Any]]:
    """Every ordered part with its monthly pattern class,
    total intake and next-month smoothed forecast."""
    parts = store.rows(
        "SELECT part_number, SUM(quantity) AS quantity FROM orders "
        "WHERE status != 'cancelled' GROUP BY part_number ORDER BY quantity DESC"
    )
    overall = monthly_series(store)
    window = (str(overall[0]["month"]), str(overall[-1]["month"])) if overall else None
    profiles = []
    for part in parts:
        series = monthly_series(store, str(part["part_number"]), window)
        quantities = [int(row["quantity"]) for row in series]
        profiles.append(
            {
                "part_number": part["part_number"],
                "total_quantity": int(part["quantity"]),
                "months": len(quantities),
                "xyz_class": xyz_class(quantities),
                "variability_bp": variability_bp(quantities),
                "forecast_next_milli": forecast_next(quantities),
            }
        )
    return profiles


def report(store: Store, alpha_bp: int = 3000) -> dict[str, Any]:
    """Intake series, forecast backtest, seasonality and the
    part pattern census for planning."""
    series = monthly_series(store)
    quantities = [int(row["quantity"]) for row in series]
    profiles = part_profiles(store)
    census = {letter: 0 for letter in "XYZ"}
    for profile in profiles:
        census[str(profile["xyz_class"])] += 1
    return {
        "months": len(series),
        "total_quantity": sum(quantities),
        "series": series,
        "forecast_next_milli": forecast_next(quantities, alpha_bp),
        "backtest": backtest(quantities, alpha_bp),
        "seasonality": seasonality(series),
        "xyz_census": census,
        "erratic_parts": [p["part_number"] for p in profiles if p["xyz_class"] == "Z"],
    }

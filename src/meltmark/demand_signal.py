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


def monthly_series(store: Store, part_number: str | None = None) -> list[dict[str, Any]]:
    """Ordered quantity per calendar month, zero-filled
    between the first and last intake month."""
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
    if not rows:
        return []
    by_month = {str(row["month"]): row for row in rows}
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

"""Reliability analytics: how often plant breaks, how long
it stays down, and whether failures are wearing out or
arriving at random.

Breakdown work orders are the failure record. Per asset the
module derives mean time between failures from completion
gaps, mean time to repair from recorded downtime, and
availability over the observed window. A Weibull shape
estimate separates infant mortality (beta below one) from
wear-out (beta above one); it is the one place floating
point is used, reported back in milli-units."""

import math
from datetime import date
from itertools import pairwise
from typing import Any

from meltmark.store import Store
from meltmark.units import parse_date


def _day(text: str) -> date:
    return parse_date(text[:10], "timestamp date")


def failure_history(store: Store) -> dict[str, list[dict[str, Any]]]:
    """Completed breakdowns grouped by asset, oldest first."""
    rows = store.rows(
        "SELECT asset_kind, asset_code, completed_at, downtime_minutes "
        "FROM work_orders WHERE kind = 'breakdown' AND status = 'completed' "
        "AND completed_at IS NOT NULL ORDER BY asset_code, completed_at, code"
    )
    history: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        history.setdefault(str(row["asset_code"]), []).append(row)
    return history


def gaps_days(failures: list[dict[str, Any]]) -> list[int]:
    """Whole days between successive failure completions."""
    days = [_day(str(failure["completed_at"])) for failure in failures]
    return [(later - earlier).days for earlier, later in pairwise(days)]


def mtbf_milli_days(failures: list[dict[str, Any]]) -> int | None:
    """Mean time between failures; None below two failures,
    where no gap has been observed yet."""
    gaps = gaps_days(failures)
    return sum(gaps) * 1000 // len(gaps) if gaps else None


def mttr_milli_minutes(failures: list[dict[str, Any]]) -> int | None:
    """Mean recorded downtime per breakdown."""
    recorded = [
        int(failure["downtime_minutes"])
        for failure in failures
        if failure["downtime_minutes"] is not None
    ]
    return sum(recorded) * 1000 // len(recorded) if recorded else None


def availability_bp(failures: list[dict[str, Any]]) -> int | None:
    """Uptime share of the observed window: window minutes
    minus downtime, over window minutes. None when the
    window is a single instant or downtime is unrecorded."""
    if len(failures) < 2:
        return None
    first = _day(str(failures[0]["completed_at"]))
    last = _day(str(failures[-1]["completed_at"]))
    window_minutes = (last - first).days * 24 * 60
    if window_minutes <= 0:
        return None
    downtime = sum(int(f["downtime_minutes"] or 0) for f in failures)
    return max(0, (window_minutes - downtime) * 10_000 // window_minutes)


def weibull_beta_milli(failures: list[dict[str, Any]]) -> int | None:
    """Weibull shape from failure gaps by median-rank
    regression on log-log axes. Below three positive gaps
    the estimate is noise and reports None."""
    gaps = sorted(gap for gap in gaps_days(failures) if gap > 0)
    if len(gaps) < 3:
        return None
    points = []
    for rank, gap in enumerate(gaps, start=1):
        fraction = (rank - 0.3) / (len(gaps) + 0.4)
        points.append((math.log(gap), math.log(-math.log(1.0 - fraction))))
    mean_x = sum(point[0] for point in points) / len(points)
    mean_y = sum(point[1] for point in points) / len(points)
    numerator = sum((x - mean_x) * (y - mean_y) for x, y in points)
    denominator = sum((x - mean_x) ** 2 for x, _ in points)
    if denominator == 0:
        return None
    return int(numerator / denominator * 1000)


def failure_mode(beta_milli: int | None) -> str:
    """Plain-language reading of the Weibull shape."""
    if beta_milli is None:
        return "insufficient_history"
    if beta_milli < 800:
        return "infant_mortality"
    if beta_milli <= 1200:
        return "random"
    return "wear_out"


def repeat_failures(failures: list[dict[str, Any]], window_days: int = 90) -> int:
    """Largest number of failures inside any rolling window;
    three or more marks a repeat-failure asset."""
    days = sorted(_day(str(failure["completed_at"])) for failure in failures)
    worst = 0
    for start in days:
        count = sum(1 for day in days if 0 <= (day - start).days < window_days)
        worst = max(worst, count)
    return worst


def asset_profiles(store: Store) -> list[dict[str, Any]]:
    """One reliability profile per asset with breakdowns,
    worst availability first."""
    profiles = []
    for asset_code, failures in failure_history(store).items():
        beta = weibull_beta_milli(failures)
        profiles.append(
            {
                "asset_code": asset_code,
                "asset_kind": failures[0]["asset_kind"],
                "failures": len(failures),
                "mtbf_milli_days": mtbf_milli_days(failures),
                "mttr_milli_minutes": mttr_milli_minutes(failures),
                "availability_bp": availability_bp(failures),
                "weibull_beta_milli": beta,
                "failure_mode": failure_mode(beta),
                "repeat_failures_90d": repeat_failures(failures),
                "downtime_minutes": sum(int(f["downtime_minutes"] or 0) for f in failures),
            }
        )
    return sorted(
        profiles,
        key=lambda p: (p["availability_bp"] is None, p["availability_bp"] or 0),
    )


def downtime_pareto(store: Store) -> list[dict[str, Any]]:
    """Downtime minutes by event category with cumulative
    share, so the vital few categories are named."""
    rows = store.rows(
        "SELECT category, COUNT(*) AS events, SUM(minutes) AS minutes "
        "FROM downtime_events GROUP BY category ORDER BY minutes DESC, category"
    )
    total = sum(int(row["minutes"]) for row in rows)
    pareto = []
    cumulative = 0
    for row in rows:
        cumulative += int(row["minutes"])
        pareto.append(
            {
                "category": row["category"],
                "events": int(row["events"]),
                "minutes": int(row["minutes"]),
                "share_bp": int(row["minutes"]) * 10_000 // total if total else None,
                "cumulative_bp": cumulative * 10_000 // total if total else None,
            }
        )
    return pareto


def report(store: Store) -> dict[str, Any]:
    """Fleet reliability: asset profiles, repeat offenders,
    wear-out assets and the downtime Pareto."""
    profiles = asset_profiles(store)
    return {
        "assets": len(profiles),
        "failures": sum(int(p["failures"]) for p in profiles),
        "downtime_minutes": sum(int(p["downtime_minutes"]) for p in profiles),
        "repeat_offenders": [p["asset_code"] for p in profiles if p["repeat_failures_90d"] >= 3],
        "wear_out_assets": [p["asset_code"] for p in profiles if p["failure_mode"] == "wear_out"],
        "profiles": profiles,
        "downtime_pareto": downtime_pareto(store),
    }

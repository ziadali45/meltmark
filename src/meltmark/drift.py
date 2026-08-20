"""Calibration drift analytics: how fast instruments wander
away from truth between calibrations, and whether their
calibration interval still fits that wander.

Each calibration records the as-found error against a
reference and the as-left error after adjustment. The
difference between one visit's as-left and the next visit's
as-found is the drift accumulated over the interval. An
instrument whose drift consumes most of its tolerance
before the interval ends needs a shorter interval; one that
barely moves is being calibrated more often than it needs."""

from itertools import pairwise
from typing import Any

from meltmark.store import Store
from meltmark.units import parse_date


def calibration_points(store: Store) -> dict[str, list[dict[str, Any]]]:
    """Calibrations grouped by instrument code, oldest first,
    with the instrument's tolerance and interval attached."""
    rows = store.rows(
        "SELECT i.code AS instrument_code, i.kind, i.tolerance_milli, "
        "i.interval_days, i.status, c.code, c.calibrated_on, c.due_on, "
        "c.reference_milli, c.as_found_milli, c.as_left_milli, c.verdict "
        "FROM calibrations c JOIN instruments i ON i.id = c.instrument_id "
        "ORDER BY i.code, c.calibrated_on, c.code"
    )
    grouped: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        row["as_found_error_milli"] = int(row["as_found_milli"]) - int(row["reference_milli"])
        row["as_left_error_milli"] = int(row["as_left_milli"]) - int(row["reference_milli"])
        grouped.setdefault(str(row["instrument_code"]), []).append(row)
    return grouped


def drift_steps(points: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Drift accumulated between successive calibrations: the
    next as-found error minus the previous as-left error,
    over the days between the two visits."""
    steps = []
    for earlier, later in pairwise(points):
        days = (
            parse_date(str(later["calibrated_on"]), "calibrated date")
            - parse_date(str(earlier["calibrated_on"]), "calibrated date")
        ).days
        drift = int(later["as_found_error_milli"]) - int(earlier["as_left_error_milli"])
        steps.append(
            {
                "from_code": earlier["code"],
                "to_code": later["code"],
                "days": days,
                "drift_milli": drift,
                "drift_per_30d_milli": drift * 30 // days if days > 0 else None,
            }
        )
    return steps


def drift_rate_milli_per_30d(points: list[dict[str, Any]]) -> int | None:
    """Mean signed drift rate across observed intervals;
    None when fewer than two calibrations exist."""
    rates = [
        int(step["drift_per_30d_milli"])
        for step in drift_steps(points)
        if step["drift_per_30d_milli"] is not None
    ]
    return sum(rates) // len(rates) if rates else None


def tolerance_use_bp(points: list[dict[str, Any]]) -> int | None:
    """Worst as-found error as basis points of tolerance;
    over 10000 means the instrument was found out of
    tolerance at least once."""
    if not points:
        return None
    tolerance = int(points[0]["tolerance_milli"])
    if tolerance <= 0:
        return None
    worst = max(abs(int(point["as_found_error_milli"])) for point in points)
    return worst * 10_000 // tolerance


def out_of_tolerance(points: list[dict[str, Any]]) -> int:
    """Visits where the as-found error exceeded tolerance."""
    if not points:
        return 0
    tolerance = int(points[0]["tolerance_milli"])
    return sum(1 for p in points if abs(int(p["as_found_error_milli"])) > tolerance)


def recommended_interval_days(points: list[dict[str, Any]]) -> int | None:
    """Interval scaled so the worst observed drift would use
    about seventy percent of tolerance, bounded between a
    week and twice the current interval. None without an
    observed drift step."""
    if len(points) < 2:
        return None
    current = int(points[0]["interval_days"])
    tolerance = int(points[0]["tolerance_milli"])
    worst_step = max(abs(int(step["drift_milli"])) for step in drift_steps(points))
    if worst_step <= 0 or tolerance <= 0:
        return min(current * 2, current + 180)
    scaled = current * tolerance * 7 // (worst_step * 10)
    return max(7, min(scaled, current * 2))


def days_to_tolerance(points: list[dict[str, Any]]) -> int | None:
    """Projected days from the latest calibration until the
    drifting error reaches tolerance, at the mean drift
    rate. None when drift is unobserved or not heading
    toward the limit."""
    if not points:
        return None
    rate = drift_rate_milli_per_30d(points)
    if not rate:
        return None
    tolerance = int(points[0]["tolerance_milli"])
    latest = int(points[-1]["as_left_error_milli"])
    headroom = tolerance - latest if rate > 0 else tolerance + latest
    if headroom <= 0:
        return 0
    return headroom * 30 // abs(rate)


def instrument_profiles(store: Store) -> list[dict[str, Any]]:
    """One drift profile per calibrated instrument, worst
    tolerance use first."""
    profiles = []
    for code, points in calibration_points(store).items():
        errors = [abs(int(point["as_found_error_milli"])) for point in points]
        profiles.append(
            {
                "instrument_code": code,
                "kind": points[0]["kind"],
                "status": points[0]["status"],
                "calibrations": len(points),
                "tolerance_milli": points[0]["tolerance_milli"],
                "interval_days": points[0]["interval_days"],
                "mean_abs_error_milli": sum(errors) // len(errors),
                "worst_abs_error_milli": max(errors),
                "tolerance_use_bp": tolerance_use_bp(points),
                "out_of_tolerance": out_of_tolerance(points),
                "drift_rate_milli_per_30d": drift_rate_milli_per_30d(points),
                "recommended_interval_days": recommended_interval_days(points),
                "days_to_tolerance": days_to_tolerance(points),
                "latest_calibrated_on": points[-1]["calibrated_on"],
            }
        )
    profiles.sort(key=lambda p: (-(p["tolerance_use_bp"] or 0), p["instrument_code"]))
    return profiles


def report(store: Store) -> dict[str, Any]:
    """Fleet drift picture: instruments found out of
    tolerance, intervals that should shorten or may lengthen,
    and the fastest drifters."""
    profiles = instrument_profiles(store)
    shorten = [
        p["instrument_code"]
        for p in profiles
        if p["recommended_interval_days"] is not None
        and int(p["recommended_interval_days"]) < int(p["interval_days"])
    ]
    lengthen = [
        p["instrument_code"]
        for p in profiles
        if p["recommended_interval_days"] is not None
        and int(p["recommended_interval_days"]) > int(p["interval_days"])
    ]
    return {
        "instruments": len(profiles),
        "calibrations": sum(int(p["calibrations"]) for p in profiles),
        "out_of_tolerance_visits": sum(int(p["out_of_tolerance"]) for p in profiles),
        "instruments_over_tolerance": [
            p["instrument_code"] for p in profiles if int(p["out_of_tolerance"]) > 0
        ],
        "shorten_interval": shorten,
        "may_lengthen_interval": lengthen,
        "worst_tolerance_use": profiles[:5],
    }

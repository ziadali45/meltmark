"""Shared machinery for the occupational-exposure surveys
(silica, noise, heat stress): the three-quarter coverage rule
before a survey may be reported, and the by-area report shape
every exposure area publishes. Table and column names come from
the closed allowlists below, never from caller input."""

from typing import Any

from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store

_SURVEY_TABLES = ("silica_samples", "noise_surveys", "heat_stress_surveys")
_MEASURES = ("twa_ug_m3", "dose_bp", "avg_wbgt_milli")
_GROUPS = ("task", "category")


def require_coverage(survey: dict[str, Any], label: str) -> None:
    """A survey reports only once readings cover at least three
    quarters of the shift, so a verdict never rests on a fragment."""
    if int(survey["sampled_minutes"]) * 4 < int(survey["shift_minutes"]) * 3:
        raise ConflictError(
            f"{label} {survey['code']} covers {survey['sampled_minutes']} of "
            f"{survey['shift_minutes']} minutes; three quarters required"
        )


def area_report(
    store: Store,
    table: str,
    measure: str,
    over_verdict: str,
    group: str,
    avg_key: str,
    worst_key: str,
    scale: int = 1,
    count_key: str = "surveys",
) -> dict[str, Any]:
    """Totals, by-area means with over-limit counts, and the worst
    group by mean measure, for one reported exposure survey table."""
    if (
        table not in _SURVEY_TABLES
        or measure not in _MEASURES
        or group not in _GROUPS
        or count_key not in ("surveys", "samples")
        or scale not in (1, 1000)
    ):
        raise ValidationError(f"unknown exposure report shape {table}/{measure}/{group}")
    totals = store.aggregate(
        f"SELECT COUNT(*) AS total, SUM(status = 'reported') AS reported, "
        f"SUM(verdict = ?) AS over_count, "
        f"COALESCE(AVG({measure}), 0) AS avg_measure FROM {table}",
        (over_verdict,),
    )
    by_area = store.rows(
        f"SELECT area, COUNT(*) AS {count_key}, "
        f"CAST(AVG({measure}) * {scale} AS INTEGER) AS {avg_key}, "
        f"SUM(verdict = ?) AS {over_verdict} FROM {table} "
        f"WHERE status = 'reported' GROUP BY area ORDER BY {avg_key} DESC, area",
        (over_verdict,),
    )
    worst = store.one(
        f"SELECT {group}, CAST(AVG({measure}) * {scale} AS INTEGER) AS {avg_key} "
        f"FROM {table} WHERE status = 'reported' GROUP BY {group} "
        f"ORDER BY {avg_key} DESC, {group} LIMIT 1"
    )
    reported = int(totals["reported"] or 0)
    return {
        count_key: int(totals["total"]),
        "reported": reported,
        over_verdict: int(totals["over_count"] or 0),
        avg_key: int(float(totals["avg_measure"]) * scale) if reported else 0,
        "by_area": by_area,
        worst_key: worst,
    }

"""Heat-stress WBGT surveys: a personal survey for one worker at
one metabolic category, built from timed WBGT readings.

The limit recorded on the survey comes from the category table
below, lowered for a worker who is not yet acclimatised, unless
the caller states a site limit explicitly. The verdict compares
the time-weighted average WBGT with that recorded limit."""

from typing import Any

from meltmark import specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Rows, Store
from meltmark.units import clean_code, clean_text, date_or_today

# Acclimatised WBGT limits in milli-degrees C by metabolic category.
_CATEGORY_LIMITS = {
    "light": 30_000,
    "moderate": 28_000,
    "heavy": 26_000,
    "very_heavy": 25_000,
}
_UNACCLIMATISED_DROP_MILLI = 2_500


def category_limit(category: str, acclimatised: bool) -> int:
    """The WBGT limit for a metabolic category, lowered while a
    worker is still acclimatising to foundry heat."""
    limit = _CATEGORY_LIMITS[category]
    return limit if acclimatised else limit - _UNACCLIMATISED_DROP_MILLI


def create_survey(
    store: Store,
    actor: str | None,
    code: str,
    area: str,
    category: str,
    worker: str,
    surveyed_on: str | None = None,
    shift_minutes: int = 480,
    acclimatised: bool = True,
    limit_wbgt_milli: int | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """Open a heat-stress survey for one worker and category."""
    cleaned = clean_code(code, "survey code")
    place = clean_text(area, "survey area")
    chosen = specs.check_member(category, specs.METABOLIC_CATEGORIES, "category")
    person = clean_text(worker, "worker")
    if not 1 <= shift_minutes <= 960:
        raise ValidationError(f"shift must be 1..960 minutes, got {shift_minutes}")
    limit = category_limit(chosen, acclimatised) if limit_wbgt_milli is None else limit_wbgt_milli
    if not 10_000 <= limit <= 45_000:
        raise ValidationError(f"limit must be 10000..45000 milli-C, got {limit}")
    day = date_or_today(surveyed_on, "surveyed on")
    store.insert_audited(
        actor,
        "heat_stress_survey",
        cleaned,
        f"area={place} category={chosen} worker={person}",
        "heat_stress_surveys",
        {
            "code": cleaned,
            "area": place,
            "category": chosen,
            "worker": person,
            "surveyed_on": day,
            "shift_minutes": shift_minutes,
            "acclimatised": int(acclimatised),
            "limit_wbgt_milli": limit,
            "notes": notes.strip(),
        },
        "heat-stress survey",
    )
    return get_survey(store, cleaned)


def _with_average(store: Store, rows: Rows) -> Rows:
    store.attach_children(rows, "heat_stress_readings", "survey_id", "readings", "period_minutes")
    for row in rows:
        readings = row["readings"]
        sampled = sum(int(r["period_minutes"]) for r in readings)
        weighted = sum(int(r["period_minutes"]) * int(r["wbgt_milli"]) for r in readings)
        row["sampled_minutes"] = sampled
        row["derived_avg_wbgt_milli"] = weighted // sampled if sampled else None
        row["peak_wbgt_milli"] = max(int(r["wbgt_milli"]) for r in readings) if readings else None
    return rows


def get_survey(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(
        "SELECT * FROM heat_stress_surveys WHERE code = ?",
        code,
        "heat-stress survey",
        "survey code",
    )
    return _with_average(store, [row])[0]


def list_surveys(
    store: Store,
    area: str | None = None,
    category: str | None = None,
    status: str | None = None,
) -> Rows:
    rows = store.filtered(
        "SELECT * FROM heat_stress_surveys",
        [
            ("area = ?", area.strip() if area else None),
            specs.member_filter("category = ?", category, specs.METABOLIC_CATEGORIES, "category"),
            specs.member_filter("status = ?", status, specs.HEAT_STRESS_STATUSES, "status"),
        ],
        "surveyed_on DESC, code",
    )
    return _with_average(store, rows)


def record_reading(
    store: Store,
    actor: str | None,
    code: str,
    survey_code: str,
    period_minutes: int,
    wbgt_milli: int,
    location: str = "",
) -> dict[str, Any]:
    """Add one timed WBGT reading to an open survey. The sampled
    minutes may not exceed the shift the survey covers."""
    cleaned = clean_code(code, "reading code")
    if period_minutes <= 0:
        raise ValidationError(f"period must be positive minutes, got {period_minutes}")
    if not 0 <= wbgt_milli <= 50_000:
        raise ValidationError(f"WBGT must be 0..50000 milli-C, got {wbgt_milli}")
    with store.audited(actor, "record_reading", "heat_stress_survey", survey_code) as entry:
        survey = get_survey(store, survey_code)
        entry.code = survey["code"]
        if survey["status"] != "open":
            raise ConflictError(f"survey {survey['code']} is reported; readings are closed")
        total = int(survey["sampled_minutes"]) + period_minutes
        if total > int(survey["shift_minutes"]):
            raise ConflictError(
                f"readings would cover {total} of {survey['shift_minutes']} shift minutes"
            )
        entry.detail = f"minutes={period_minutes} wbgt_milli={wbgt_milli}"
        store.insert_audited_row(
            entry,
            "heat_stress_readings",
            {
                "code": cleaned,
                "survey_id": survey["id"],
                "period_minutes": period_minutes,
                "wbgt_milli": wbgt_milli,
                "location": location.strip(),
            },
            "heat-stress reading",
            cleaned,
        )
    return get_survey(store, survey_code)


def report_survey(store: Store, actor: str | None, code: str) -> dict[str, Any]:
    """Report a survey once readings cover at least three quarters
    of the shift, recording the average WBGT and its verdict. An
    average within one degree of the limit is near the limit."""
    with store.audited(actor, "report", "heat_stress_survey", code) as entry:
        survey = get_survey(store, code)
        entry.code = survey["code"]
        if survey["status"] != "open":
            raise ConflictError(f"survey {survey['code']} is already reported")
        if int(survey["sampled_minutes"]) * 4 < int(survey["shift_minutes"]) * 3:
            raise ConflictError(
                f"survey {survey['code']} covers {survey['sampled_minutes']} of "
                f"{survey['shift_minutes']} minutes; three quarters required"
            )
        average = int(survey["derived_avg_wbgt_milli"])
        limit = int(survey["limit_wbgt_milli"])
        if average > limit:
            verdict = "over_limit"
        elif average >= limit - 1_000:
            verdict = "near_limit"
        else:
            verdict = "within"
        entry.detail = f"avg_wbgt_milli={average} limit={limit} verdict={verdict}"
        store.conn.execute(
            "UPDATE heat_stress_surveys SET status = 'reported', "
            "avg_wbgt_milli = ?, verdict = ? WHERE id = ?",
            (average, verdict, survey["id"]),
        )
    return get_survey(store, code)


def heat_stress_report(store: Store) -> dict[str, Any]:
    """Reported surveys by area with mean WBGT and over-limit count,
    plus the category with the highest mean WBGT."""
    totals = store.aggregate(
        "SELECT COUNT(*) AS surveys, SUM(status = 'reported') AS reported, "
        "SUM(verdict = 'over_limit') AS over_limit, "
        "COALESCE(AVG(avg_wbgt_milli), 0) AS avg_wbgt FROM heat_stress_surveys"
    )
    by_area = store.rows(
        "SELECT area, COUNT(*) AS surveys, "
        "CAST(AVG(avg_wbgt_milli) AS INTEGER) AS avg_wbgt_milli, "
        "SUM(verdict = 'over_limit') AS over_limit FROM heat_stress_surveys "
        "WHERE status = 'reported' GROUP BY area ORDER BY avg_wbgt_milli DESC, area"
    )
    worst_category = store.one(
        "SELECT category, CAST(AVG(avg_wbgt_milli) AS INTEGER) AS avg_wbgt_milli "
        "FROM heat_stress_surveys WHERE status = 'reported' GROUP BY category "
        "ORDER BY avg_wbgt_milli DESC, category LIMIT 1"
    )
    reported = int(totals["reported"] or 0)
    return {
        "surveys": int(totals["surveys"]),
        "reported": reported,
        "over_limit": int(totals["over_limit"] or 0),
        "avg_wbgt_milli": int(float(totals["avg_wbgt"])) if reported else 0,
        "by_area": by_area,
        "worst_category": worst_category,
    }

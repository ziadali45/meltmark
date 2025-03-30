"""Shared machinery for the occupational-exposure surveys
(silica, noise, heat stress): the three-quarter coverage rule
before a survey may be reported, and the by-area report shape
every exposure area publishes. Table and column names come from
the closed allowlists below, never from caller input."""

from collections.abc import Callable
from typing import Any

from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store
from meltmark.units import clean_code, clean_text, date_or_today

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


def require_open_survey(survey: dict[str, Any], label: str = "survey") -> None:
    """Refuse to report a survey that is already reported."""
    if survey["status"] != "open":
        raise ConflictError(f"{label} {survey['code']} is already reported")


def open_survey(
    store: Store,
    actor: str | None,
    code: str,
    area: str,
    group: str,
    worker: str,
    *,
    entity: str,
    table: str,
    label: str,
    code_label: str,
    area_label: str,
    group_column: str,
    day_column: str,
    day_value: str | None,
    day_label: str,
    shift_minutes: int,
    extra: dict[str, Any],
    load: Callable[[Store, str], dict[str, Any]],
) -> dict[str, Any]:
    """Open one exposure survey: shared code/area/worker cleaning,
    shift bounds and audited insert. The caller validates its own
    grouping vocabulary and limit columns, passed in ``extra``;
    table and column names are internal constants."""
    if table not in _SURVEY_TABLES or group_column not in _GROUPS:
        raise ValidationError(f"unknown exposure survey shape {table}/{group_column}")
    cleaned = clean_code(code, code_label)
    place = clean_text(area, area_label)
    person = clean_text(worker, "worker")
    if not 1 <= shift_minutes <= 960:
        raise ValidationError(f"shift must be 1..960 minutes, got {shift_minutes}")
    store.insert_audited(
        actor,
        entity,
        cleaned,
        f"area={place} {group_column}={group} worker={person}",
        table,
        {
            "code": cleaned,
            "area": place,
            group_column: group,
            "worker": person,
            day_column: date_or_today(day_value, day_label),
            "shift_minutes": shift_minutes,
            **extra,
        },
        label,
    )
    return load(store, cleaned)


def record_timed_reading(
    store: Store,
    actor: str | None,
    *,
    entity: str,
    readings_table: str,
    reading_label: str,
    code: str,
    survey_code: str,
    load: Callable[[Store, str], dict[str, Any]],
    period_minutes: int,
    values: dict[str, Any],
    detail: str,
    parent_column: str = "survey_id",
    subject_label: str = "survey",
) -> None:
    """Add one timed reading to an open survey. The sampled minutes
    may not exceed the shift the survey covers, and readings close
    once the survey is reported. ``values`` carries the reading's
    own measured columns; table and entity names are the caller's
    internal constants."""
    cleaned = clean_code(code, "reading code")
    if parent_column not in ("survey_id", "sample_id"):
        raise ValidationError(f"unknown reading parent column {parent_column}")
    if period_minutes <= 0:
        raise ValidationError(f"period must be positive minutes, got {period_minutes}")
    with store.audited(actor, "record_reading", entity, survey_code) as entry:
        survey = load(store, survey_code)
        entry.code = survey["code"]
        if survey["status"] != "open":
            raise ConflictError(
                f"{subject_label} {survey['code']} is reported; readings are closed"
            )
        total = int(survey["sampled_minutes"]) + period_minutes
        if total > int(survey["shift_minutes"]):
            raise ConflictError(
                f"readings would cover {total} of {survey['shift_minutes']} shift minutes"
            )
        entry.detail = detail
        store.insert_audited_row(
            entry,
            readings_table,
            {
                "code": cleaned,
                parent_column: survey["id"],
                "period_minutes": period_minutes,
                **values,
            },
            reading_label,
            cleaned,
        )


_REPORT_COLUMNS = ("dose_bp", "twa_db_milli", "avg_wbgt_milli", "twa_ug_m3", "verdict")


def report_survey(
    store: Store,
    actor: str | None,
    code: str,
    *,
    entity: str,
    table: str,
    load: Callable[[Store, str], dict[str, Any]],
    outcome: Callable[[dict[str, Any]], tuple[str, dict[str, Any]]],
    coverage_label: str = "survey",
) -> dict[str, Any]:
    """Report one exposure survey: open and coverage guards, the
    caller's verdict outcome, and the audited status update.

    ``outcome`` receives the decorated survey and returns the audit
    detail plus the measured columns to record beside the reported
    status. Table and column names are internal constants checked
    against the allowlists above, never caller input."""
    if table not in _SURVEY_TABLES:
        raise ValidationError(f"unknown exposure table {table}")
    with store.audited(actor, "report", entity, code) as entry:
        survey = load(store, code)
        entry.code = survey["code"]
        require_open_survey(survey, coverage_label)
        require_coverage(survey, coverage_label)
        detail, columns = outcome(survey)
        unknown = [name for name in columns if name not in _REPORT_COLUMNS]
        if unknown or "verdict" not in columns:
            raise ValidationError(f"unknown report columns {unknown}")
        assignments = ", ".join(f"{name} = ?" for name in columns)
        entry.detail = detail
        store.conn.execute(
            f"UPDATE {table} SET status = 'reported', {assignments} WHERE id = ?",
            (*columns.values(), survey["id"]),
        )
    return load(store, code)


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


def worker_register(store: Store, worker: str) -> dict[str, Any]:
    """One worker's occupational-hygiene record across every survey
    area: reported silica, noise and heat-stress results with their
    worst verdicts, plus the latest respirator fit test. A worker
    with no record in an area shows an empty section, never a
    silently assumed pass."""
    person = worker.strip()
    if not person:
        raise ValidationError("worker must not be empty")
    silica = store.rows(
        "SELECT code, area, task, sampled_on, twa_ug_m3, limit_ug_m3, verdict "
        "FROM silica_samples WHERE worker = ? AND status = 'reported' "
        "ORDER BY sampled_on, code",
        (person,),
    )
    noise = store.rows(
        "SELECT code, area, task, surveyed_on, dose_bp, twa_db_milli, verdict "
        "FROM noise_surveys WHERE worker = ? AND status = 'reported' "
        "ORDER BY surveyed_on, code",
        (person,),
    )
    heat = store.rows(
        "SELECT code, area, category, surveyed_on, avg_wbgt_milli, "
        "limit_wbgt_milli, verdict FROM heat_stress_surveys "
        "WHERE worker = ? AND status = 'reported' ORDER BY surveyed_on, code",
        (person,),
    )
    fit = store.one(
        "SELECT code, mask_model, kind, tested_on, overall_factor, verdict, "
        "next_due_on FROM respirator_fit_tests "
        "WHERE worker = ? AND status = 'reported' "
        "ORDER BY tested_on DESC, code DESC LIMIT 1",
        (person,),
    )
    over = {
        "silica": sum(1 for row in silica if row["verdict"] == "over_limit"),
        "noise": sum(1 for row in noise if row["verdict"] == "over_dose"),
        "heat_stress": sum(1 for row in heat if row["verdict"] == "over_limit"),
    }
    return {
        "worker": person,
        "silica_samples": silica,
        "noise_surveys": noise,
        "heat_stress_surveys": heat,
        "latest_fit_test": fit,
        "over_limit_counts": over,
        "any_over_limit": any(over.values()),
    }


def area_summary(store: Store) -> dict[str, Any]:
    """Reported exposure results grouped by area across silica,
    noise and heat stress, so the worst area is visible at once
    instead of inside three separate reports."""
    areas: dict[str, dict[str, int]] = {}
    queries = (
        ("silica", "silica_samples", "over_limit"),
        ("noise", "noise_surveys", "over_dose"),
        ("heat_stress", "heat_stress_surveys", "over_limit"),
    )
    for label, table, over_verdict in queries:
        if table not in _SURVEY_TABLES:
            raise ValidationError(f"unknown exposure table {table}")
        rows = store.rows(
            f"SELECT area, COUNT(*) AS reported, "
            f"SUM(verdict = ?) AS over_count FROM {table} "
            "WHERE status = 'reported' GROUP BY area",
            (over_verdict,),
        )
        for row in rows:
            entry = areas.setdefault(
                row["area"], {"silica": 0, "noise": 0, "heat_stress": 0, "over": 0}
            )
            entry[label] = int(row["reported"])
            entry["over"] += int(row["over_count"] or 0)
    ranked = [
        {"area": area, **counts}
        for area, counts in sorted(areas.items(), key=lambda item: (-item[1]["over"], item[0]))
    ]
    return {"areas": ranked, "worst_area": ranked[0] if ranked else None}

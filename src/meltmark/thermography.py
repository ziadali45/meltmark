"""Thermography: infrared surveys find the loose connection
before it finds the fire brigade.

A hotspot is graded by its temperature rise over a reference
point, corrected to full load because resistive heating
grows with the square of current: a modest rise at half
load is a serious rise at full load. Severity bands follow
common thermography practice, from monitor through plan and
urgent to immediate repair."""

from typing import Any

from meltmark import entities, specs
from meltmark.errors import ValidationError
from meltmark.store import Rows, Store
from meltmark.units import clean_code, clean_text, date_or_today


def corrected_delta_tenth_c(temperature_tenth_c: int, reference_tenth_c: int, load_bp: int) -> int:
    """Temperature rise corrected to full load. Load is basis
    points of rated current; heating scales with its square,
    so the correction divides by the square of the load
    fraction. A survey under a fifth of rated load cannot
    grade a hotspot and is refused."""
    if load_bp < 2000 or load_bp > 10_000:
        raise ValidationError("load must be between 2000 and 10000 basis points to grade")
    delta = temperature_tenth_c - reference_tenth_c
    return delta * 10_000 * 10_000 // (load_bp * load_bp)


def severity_for_delta(delta_tenth_c: int) -> str:
    """Severity band for a corrected temperature rise:
    under 10C monitor, 10-20 plan, 20-40 urgent, over 40
    immediate. A point cooler than its reference monitors."""
    if delta_tenth_c > 400:
        return "immediate"
    if delta_tenth_c > 200:
        return "urgent"
    if delta_tenth_c > 100:
        return "plan"
    return "monitor"


def create_survey(
    store: Store,
    actor: str | None,
    code: str,
    asset_code: str,
    asset_kind: str,
    ambient_tenth_c: int,
    surveyed_on: str | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """Open one thermography survey of an asset."""
    cleaned = clean_code(code, "survey code")
    checked_kind = specs.check_member(asset_kind, specs.THERMOGRAPHY_ASSETS, "asset kind")
    store.insert_audited(
        actor,
        "thermography_survey",
        cleaned,
        f"asset={asset_code.strip()} kind={checked_kind}",
        "thermography_surveys",
        {
            "code": cleaned,
            "asset_code": clean_text(asset_code, "asset code"),
            "asset_kind": checked_kind,
            "ambient_tenth_c": ambient_tenth_c,
            "surveyed_on": date_or_today(surveyed_on, "surveyed date"),
            "notes": notes.strip(),
        },
        "thermography survey",
    )
    return get_survey(store, cleaned)


def _decorate(store: Store, rows: Rows) -> Rows:
    store.attach_children(rows, "thermography_hotspots", "survey_id", "hotspots", "severity, code")
    for row in rows:
        hotspots = row["hotspots"]
        for hotspot in hotspots:
            hotspot["delta_tenth_c"] = corrected_delta_tenth_c(
                int(hotspot["temperature_tenth_c"]),
                int(hotspot["reference_tenth_c"]),
                int(hotspot["load_bp"]),
            )
            hotspot["open"] = hotspot["resolved_on"] is None
        open_hotspots = [h for h in hotspots if h["open"]]
        row["hotspots_count"] = len(hotspots)
        row["open_hotspots"] = len(open_hotspots)
        row["worst_severity"] = next(
            (
                severity
                for severity in ("immediate", "urgent", "plan", "monitor")
                if any(h["severity"] == severity for h in open_hotspots)
            ),
            None,
        )
        row["max_delta_tenth_c"] = max((int(h["delta_tenth_c"]) for h in hotspots), default=None)
    return rows


get_survey = entities.code_getter("thermography_surveys", "thermography survey", _decorate)
list_surveys = entities.plain_lister("thermography_surveys", _decorate, "surveyed_on, code")


def record_hotspot(
    store: Store,
    actor: str | None,
    code: str,
    survey_code: str,
    point: str,
    temperature_tenth_c: int,
    reference_tenth_c: int,
    load_bp: int = 10_000,
    notes: str = "",
) -> dict[str, Any]:
    """Record one hotspot; severity is graded at recording
    time from the load-corrected rise."""
    cleaned = clean_code(code, "hotspot code")
    survey = get_survey(store, survey_code)
    delta = corrected_delta_tenth_c(temperature_tenth_c, reference_tenth_c, load_bp)
    severity = severity_for_delta(delta)
    store.insert_audited(
        actor,
        "thermography_hotspot",
        cleaned,
        f"survey={survey['code']} point={point.strip()} severity={severity}",
        "thermography_hotspots",
        {
            "code": cleaned,
            "survey_id": survey["id"],
            "point": clean_text(point, "point"),
            "temperature_tenth_c": temperature_tenth_c,
            "reference_tenth_c": reference_tenth_c,
            "load_bp": load_bp,
            "severity": severity,
            "resolved_on": None,
            "notes": notes.strip(),
        },
        "thermography hotspot",
    )
    return get_survey(store, str(survey["code"]))


def resolve_hotspot(
    store: Store,
    actor: str | None,
    code: str,
    resolved_on: str | None = None,
) -> dict[str, Any]:
    """Mark a hotspot repaired; resolving twice is refused."""
    cleaned = clean_code(code, "hotspot code")
    with store.audited(actor, "thermography_resolve", "thermography_hotspot", cleaned) as entry:
        row = store.by_code(
            "SELECT h.*, s.code AS survey_code FROM thermography_hotspots h "
            "JOIN thermography_surveys s ON s.id = h.survey_id WHERE h.code = ?",
            cleaned,
            "thermography hotspot",
            "hotspot code",
        )
        entry.code = row["code"]
        if row["resolved_on"] is not None:
            raise ValidationError(f"hotspot {row['code']} is already resolved")
        day = date_or_today(resolved_on, "resolved date")
        entry.detail = f"resolved_on={day}"
        store.conn.execute(
            "UPDATE thermography_hotspots SET resolved_on = ? WHERE id = ?", (day, row["id"])
        )
    return get_survey(store, str(row["survey_code"]))


def report(store: Store) -> dict[str, Any]:
    """Open hotspots by severity, the assets carrying them
    and the worst corrected rises still open."""
    surveys = list_surveys(store)
    open_hotspots = [
        {**hotspot, "asset_code": survey["asset_code"], "survey_code": survey["code"]}
        for survey in surveys
        for hotspot in survey["hotspots"]
        if hotspot["open"]
    ]
    by_severity = {
        severity: sum(1 for h in open_hotspots if h["severity"] == severity)
        for severity in specs.HOTSPOT_SEVERITIES
    }
    worst = sorted(open_hotspots, key=lambda h: -int(h["delta_tenth_c"]))[:5]
    return {
        "surveys": len(surveys),
        "open_hotspots": len(open_hotspots),
        "by_severity": by_severity,
        "assets_with_open": sorted({str(h["asset_code"]) for h in open_hotspots}),
        "worst_open": [
            {
                "code": h["code"],
                "asset_code": h["asset_code"],
                "point": h["point"],
                "severity": h["severity"],
                "delta_tenth_c": h["delta_tenth_c"],
            }
            for h in worst
        ],
    }

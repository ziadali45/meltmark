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

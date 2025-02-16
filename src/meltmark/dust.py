"""Dust-collector (baghouse) inspections: one inspection per unit
visit, recording differential pressure across the bags and a
condition finding per component.

Differential pressure reads both ways. A healthy collector sits
in a middle band; far below it suggests torn bags or a casing
leak letting air bypass the media, far above it blinded bags the
cleaning system can no longer clear. The verdict combines the
pressure band with the component findings."""

from typing import Any

from meltmark import specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Rows, Store
from meltmark.units import as_of_date, clean_code, clean_text, date_or_today, parse_date

# Healthy differential-pressure band in pascals. Below the low
# edge the media is probably bypassed; above the high edge the
# bags are blinding; beyond the critical edge capture is failing.
_DP_LOW_PA = 800
_DP_HIGH_PA = 1800
_DP_CRITICAL_PA = 2500


def pressure_band(differential_pressure_pa: int) -> str:
    """Name the band a differential-pressure reading falls in."""
    if differential_pressure_pa < _DP_LOW_PA:
        return "low"
    if differential_pressure_pa <= _DP_HIGH_PA:
        return "normal"
    if differential_pressure_pa <= _DP_CRITICAL_PA:
        return "high"
    return "critical"


def create_inspection(
    store: Store,
    actor: str | None,
    code: str,
    unit: str,
    differential_pressure_pa: int,
    area: str = "",
    inlet_temp_c: int | None = None,
    inspected_on: str | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """Open a dust-collector inspection with its pressure reading."""
    cleaned = clean_code(code, "inspection code")
    collector = clean_text(unit, "unit")
    if differential_pressure_pa < 0:
        raise ValidationError(
            f"differential pressure must not be negative, got {differential_pressure_pa}"
        )
    if inlet_temp_c is not None and not -20 <= inlet_temp_c <= 400:
        raise ValidationError(f"inlet temperature must be -20..400 C, got {inlet_temp_c}")
    day = date_or_today(inspected_on, "inspected on")
    store.insert_audited(
        actor,
        "dust_inspection",
        cleaned,
        f"unit={collector} dp_pa={differential_pressure_pa}",
        "dust_inspections",
        {
            "code": cleaned,
            "unit": collector,
            "area": area.strip(),
            "inspected_on": day,
            "differential_pressure_pa": differential_pressure_pa,
            "inlet_temp_c": inlet_temp_c,
            "notes": notes.strip(),
        },
        "dust inspection",
    )
    return get_inspection(store, cleaned)


def _with_findings(store: Store, rows: Rows) -> Rows:
    store.attach_children(rows, "dust_findings", "inspection_id", "findings", "component")
    for row in rows:
        row["pressure_band"] = pressure_band(int(row["differential_pressure_pa"]))
        row["damaged_components"] = [
            f["component"] for f in row["findings"] if f["condition"] == "damaged"
        ]
        row["worn_components"] = [
            f["component"] for f in row["findings"] if f["condition"] == "worn"
        ]
    return rows


def get_inspection(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(
        "SELECT * FROM dust_inspections WHERE code = ?",
        code,
        "dust inspection",
        "inspection code",
    )
    return _with_findings(store, [row])[0]


def list_inspections(store: Store, unit: str | None = None, status: str | None = None) -> Rows:
    rows = store.filtered(
        "SELECT * FROM dust_inspections",
        [
            ("unit = ?", unit.strip() if unit else None),
            specs.member_filter("status = ?", status, specs.DUST_STATUSES, "status"),
        ],
        "inspected_on DESC, code",
    )
    return _with_findings(store, rows)


def record_finding(
    store: Store,
    actor: str | None,
    code: str,
    inspection_code: str,
    component: str,
    condition: str,
    note: str = "",
) -> dict[str, Any]:
    """Record one component condition on an open inspection."""
    cleaned = clean_code(code, "finding code")
    part = specs.check_member(component, specs.COLLECTOR_COMPONENTS, "component")
    state = specs.check_member(condition, specs.COLLECTOR_CONDITIONS, "condition")
    with store.audited(actor, "record_finding", "dust_inspection", inspection_code) as entry:
        inspection = get_inspection(store, inspection_code)
        entry.code = inspection["code"]
        if inspection["status"] != "open":
            raise ConflictError(f"inspection {inspection['code']} is reported; findings are closed")
        if any(f["component"] == part for f in inspection["findings"]):
            raise ConflictError(f"inspection {inspection['code']} already records {part}")
        entry.detail = f"component={part} condition={state}"
        store.insert_audited_row(
            entry,
            "dust_findings",
            {
                "code": cleaned,
                "inspection_id": inspection["id"],
                "component": part,
                "condition": state,
                "note": note.strip(),
            },
            "dust finding",
            cleaned,
        )
    return get_inspection(store, inspection_code)


def report_inspection(store: Store, actor: str | None, code: str) -> dict[str, Any]:
    """Report an inspection once at least the bags and fan have
    findings. A critical pressure or any damaged component needs
    action; a low or high band or worn components go on watch."""
    with store.audited(actor, "report", "dust_inspection", code) as entry:
        inspection = get_inspection(store, code)
        entry.code = inspection["code"]
        if inspection["status"] != "open":
            raise ConflictError(f"inspection {inspection['code']} is already reported")
        recorded = {f["component"] for f in inspection["findings"]}
        missing = [part for part in ("bags", "fan") if part not in recorded]
        if missing:
            raise ConflictError(f"findings missing for: {', '.join(missing)}")
        band = inspection["pressure_band"]
        if band == "critical" or inspection["damaged_components"]:
            verdict = "action_required"
        elif band in ("low", "high") or inspection["worn_components"]:
            verdict = "watch"
        else:
            verdict = "normal"
        entry.detail = f"band={band} verdict={verdict}"
        store.conn.execute(
            "UPDATE dust_inspections SET status = 'reported', verdict = ? WHERE id = ?",
            (verdict, inspection["id"]),
        )
    return get_inspection(store, code)


def dust_report(store: Store, as_of: str | None = None) -> dict[str, Any]:
    """Latest reported verdict per unit, plus units whose last
    reported inspection is more than thirty days old."""
    day = as_of_date(as_of)
    totals = store.aggregate(
        "SELECT COUNT(*) AS inspections, SUM(status = 'reported') AS reported, "
        "SUM(verdict = 'action_required') AS action_required, "
        "SUM(verdict = 'watch') AS watch FROM dust_inspections"
    )
    latest = store.rows(
        "SELECT unit, code, inspected_on, differential_pressure_pa, verdict "
        "FROM dust_inspections WHERE status = 'reported' AND (unit, inspected_on) IN "
        "(SELECT unit, MAX(inspected_on) FROM dust_inspections "
        "WHERE status = 'reported' GROUP BY unit) ORDER BY unit"
    )
    overdue = [
        row for row in latest if (day - parse_date(row["inspected_on"], "inspected on")).days > 30
    ]
    return {
        "as_of": day.isoformat(),
        "inspections": int(totals["inspections"]),
        "reported": int(totals["reported"] or 0),
        "action_required": int(totals["action_required"] or 0),
        "watch": int(totals["watch"] or 0),
        "latest_by_unit": latest,
        "overdue_units": overdue,
    }

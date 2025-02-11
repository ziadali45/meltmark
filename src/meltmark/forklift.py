"""Forklift pre-shift inspections: the operator walks the truck
before the shift and records a condition for every component on
the checklist.

The verdict is deliberately blunt. One critical finding (a
cracked fork, a leaking hydraulic line, brakes that do not hold)
takes the truck out of service until repaired; a plain defect
schedules the repair while the truck keeps working; anything
else is fit for the shift."""

from typing import Any

from meltmark import specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Rows, Store
from meltmark.units import as_of_date, clean_code, clean_text, date_or_today


def create_inspection(
    store: Store,
    actor: str | None,
    code: str,
    truck: str,
    operator: str,
    shift: str = "",
    hour_meter: int | None = None,
    inspected_on: str | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """Open a pre-shift inspection for one truck and operator."""
    cleaned = clean_code(code, "inspection code")
    vehicle = clean_text(truck, "truck")
    driver = clean_text(operator, "operator")
    if hour_meter is not None and hour_meter < 0:
        raise ValidationError(f"hour meter must not be negative, got {hour_meter}")
    day = date_or_today(inspected_on, "inspected on")
    store.insert_audited(
        actor,
        "forklift_inspection",
        cleaned,
        f"truck={vehicle} operator={driver}",
        "forklift_inspections",
        {
            "code": cleaned,
            "truck": vehicle,
            "operator": driver,
            "inspected_on": day,
            "shift": shift.strip(),
            "hour_meter": hour_meter,
            "notes": notes.strip(),
        },
        "forklift inspection",
    )
    return get_inspection(store, cleaned)


def _with_findings(store: Store, rows: Rows) -> Rows:
    store.attach_children(rows, "forklift_findings", "inspection_id", "findings", "component")
    for row in rows:
        row["critical_components"] = [
            f["component"] for f in row["findings"] if f["condition"] == "critical"
        ]
        row["defect_components"] = [
            f["component"] for f in row["findings"] if f["condition"] == "defect"
        ]
        recorded = {f["component"] for f in row["findings"]}
        row["unchecked_components"] = [
            part for part in specs.FORKLIFT_COMPONENTS if part not in recorded
        ]
    return rows


def get_inspection(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(
        "SELECT * FROM forklift_inspections WHERE code = ?",
        code,
        "forklift inspection",
        "inspection code",
    )
    return _with_findings(store, [row])[0]


def list_inspections(store: Store, truck: str | None = None, status: str | None = None) -> Rows:
    rows = store.filtered(
        "SELECT * FROM forklift_inspections",
        [
            ("truck = ?", truck.strip() if truck else None),
            specs.member_filter("status = ?", status, specs.FORKLIFT_STATUSES, "status"),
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
    """Record one checklist component condition on an inspection."""
    cleaned = clean_code(code, "finding code")
    part = specs.check_member(component, specs.FORKLIFT_COMPONENTS, "component")
    state = specs.check_member(condition, specs.FORKLIFT_CONDITIONS, "condition")
    with store.audited(actor, "record_finding", "forklift_inspection", inspection_code) as entry:
        inspection = get_inspection(store, inspection_code)
        entry.code = inspection["code"]
        if inspection["status"] != "open":
            raise ConflictError(f"inspection {inspection['code']} is reported; findings are closed")
        if any(f["component"] == part for f in inspection["findings"]):
            raise ConflictError(f"inspection {inspection['code']} already records {part}")
        entry.detail = f"component={part} condition={state}"
        store.insert_audited_row(
            entry,
            "forklift_findings",
            {
                "code": cleaned,
                "inspection_id": inspection["id"],
                "component": part,
                "condition": state,
                "note": note.strip(),
            },
            "forklift finding",
            cleaned,
        )
    return get_inspection(store, inspection_code)


def report_inspection(store: Store, actor: str | None, code: str) -> dict[str, Any]:
    """Report an inspection once the whole checklist is recorded.
    A critical finding takes the truck out of service; a defect
    schedules repair; a clean checklist is fit for the shift."""
    with store.audited(actor, "report", "forklift_inspection", code) as entry:
        inspection = get_inspection(store, code)
        entry.code = inspection["code"]
        if inspection["status"] != "open":
            raise ConflictError(f"inspection {inspection['code']} is already reported")
        if inspection["unchecked_components"]:
            missing = ", ".join(inspection["unchecked_components"])
            raise ConflictError(f"checklist incomplete: {missing}")
        if inspection["critical_components"]:
            verdict = "out_of_service"
        elif inspection["defect_components"]:
            verdict = "repair_scheduled"
        else:
            verdict = "fit"
        entry.detail = f"truck={inspection['truck']} verdict={verdict}"
        store.conn.execute(
            "UPDATE forklift_inspections SET status = 'reported', verdict = ? WHERE id = ?",
            (verdict, inspection["id"]),
        )
    return get_inspection(store, code)


def forklift_report(store: Store, as_of: str | None = None) -> dict[str, Any]:
    """Latest verdict per truck, the trucks currently out of
    service on their latest inspection, and defect counts by
    component across reported inspections."""
    day = as_of_date(as_of)
    totals = store.aggregate(
        "SELECT COUNT(*) AS inspections, SUM(status = 'reported') AS reported, "
        "SUM(verdict = 'out_of_service') AS out_of_service, "
        "SUM(verdict = 'repair_scheduled') AS repair_scheduled "
        "FROM forklift_inspections"
    )
    latest = store.rows(
        "SELECT truck, code, inspected_on, verdict FROM forklift_inspections "
        "WHERE status = 'reported' AND (truck, inspected_on, code) IN "
        "(SELECT truck, MAX(inspected_on), MAX(code) FROM forklift_inspections "
        "WHERE status = 'reported' GROUP BY truck) ORDER BY truck"
    )
    defects = store.rows(
        "SELECT f.component, COUNT(*) AS defects, "
        "SUM(f.condition = 'critical') AS critical "
        "FROM forklift_findings f JOIN forklift_inspections i ON i.id = f.inspection_id "
        "WHERE i.status = 'reported' AND f.condition != 'ok' "
        "GROUP BY f.component ORDER BY defects DESC, f.component"
    )
    return {
        "as_of": day.isoformat(),
        "inspections": int(totals["inspections"]),
        "reported": int(totals["reported"] or 0),
        "out_of_service": int(totals["out_of_service"] or 0),
        "repair_scheduled": int(totals["repair_scheduled"] or 0),
        "latest_by_truck": latest,
        "trucks_out_of_service": [row for row in latest if row["verdict"] == "out_of_service"],
        "defects_by_component": defects,
    }

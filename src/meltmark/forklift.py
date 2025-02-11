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
from meltmark.units import clean_code, clean_text, date_or_today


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

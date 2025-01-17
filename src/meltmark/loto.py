"""Lockout/tagout procedures: one written procedure per equipment
item, naming every energy source that can move, heat, pressurise
or drop something on the person doing the work.

A procedure stays a draft until each energy source carries an
isolation point, a lock device and a verification step; only then
can it be activated. A passed periodic audit records the review
and sets the next annual due date."""

from typing import Any

from meltmark import specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Rows, Store
from meltmark.units import clean_code, clean_text


def create_procedure(
    store: Store,
    actor: str | None,
    code: str,
    equipment: str,
    area: str = "",
    revision: int = 1,
    notes: str = "",
) -> dict[str, Any]:
    """Open a draft lockout procedure for one equipment item."""
    cleaned = clean_code(code, "procedure code")
    item = clean_text(equipment, "equipment")
    if revision <= 0:
        raise ValidationError(f"revision must be positive, got {revision}")
    store.insert_audited(
        actor,
        "loto_procedure",
        cleaned,
        f"equipment={item} revision={revision}",
        "loto_procedures",
        {
            "code": cleaned,
            "equipment": item,
            "area": area.strip(),
            "revision": revision,
            "status": "draft",
            "notes": notes.strip(),
        },
        "loto procedure",
    )
    return get_procedure(store, cleaned)


def _with_sources(store: Store, rows: Rows) -> Rows:
    store.attach_children(rows, "loto_energy_sources", "procedure_id", "energy_sources", "id")
    store.attach_children(rows, "loto_audits", "procedure_id", "audits", "audited_on")
    for row in rows:
        sources = row["energy_sources"]
        row["energy_kinds"] = sorted({source["energy_kind"] for source in sources})
        row["incomplete_sources"] = [
            source["code"]
            for source in sources
            if not source["lock_device"] or not source["verification"]
        ]
        row["ready_to_activate"] = bool(sources) and not row["incomplete_sources"]
    return rows


def get_procedure(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(
        "SELECT * FROM loto_procedures WHERE code = ?", code, "loto procedure", "procedure code"
    )
    return _with_sources(store, [row])[0]


def list_procedures(store: Store, area: str | None = None, status: str | None = None) -> Rows:
    rows = store.filtered(
        "SELECT * FROM loto_procedures",
        [
            ("area = ?", area.strip() if area else None),
            specs.member_filter("status = ?", status, specs.LOTO_STATUSES, "status"),
        ],
        "equipment, code",
    )
    return _with_sources(store, rows)


def add_energy_source(
    store: Store,
    actor: str | None,
    code: str,
    procedure_code: str,
    energy_kind: str,
    isolation_point: str,
    lock_device: str = "",
    verification: str = "",
) -> dict[str, Any]:
    """Add one energy source to a draft procedure. The isolation
    point is mandatory now; lock device and verification may be
    completed before activation, which refuses incomplete rows."""
    cleaned = clean_code(code, "energy source code")
    kind = specs.check_member(energy_kind, specs.LOTO_ENERGY_KINDS, "energy kind")
    point = clean_text(isolation_point, "isolation point")
    with store.audited(actor, "add_energy_source", "loto_procedure", procedure_code) as entry:
        procedure = get_procedure(store, procedure_code)
        entry.code = procedure["code"]
        if procedure["status"] != "draft":
            raise ConflictError(
                f"procedure {procedure['code']} is {procedure['status']}; "
                "energy sources change only in draft"
            )
        entry.detail = f"energy={kind} point={point}"
        store.insert_audited_row(
            entry,
            "loto_energy_sources",
            {
                "code": cleaned,
                "procedure_id": procedure["id"],
                "energy_kind": kind,
                "isolation_point": point,
                "lock_device": lock_device.strip(),
                "verification": verification.strip(),
            },
            "loto energy source",
            cleaned,
        )
    return get_procedure(store, procedure_code)

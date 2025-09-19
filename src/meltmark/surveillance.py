"""Health surveillance programmes: exposure checks for noise,
dust, vibration, skin and respiratory risks, run on an
interval for enrolled crew.

Programmes enrol people by employee code only. A test records
pass, review or refer and sets the next due date from the
programme interval; a refer result opens a referral that
stays on the report until it is closed. The records hold
programme facts, never diagnoses or clinical detail."""

from typing import Any

from meltmark import specs, transitions
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Rows, Store
from meltmark.units import clean_code, clean_text, date_or_today, due_after


def create_programme(
    store: Store,
    actor: str | None,
    code: str,
    name: str,
    kind: str,
    interval_days: int = 365,
    notes: str = "",
) -> dict[str, Any]:
    """Start one surveillance programme on a test interval."""
    cleaned = clean_code(code, "programme code")
    if kind not in specs.SURVEILLANCE_KINDS:
        raise ValidationError(f"kind must be one of {', '.join(specs.SURVEILLANCE_KINDS)}")
    if interval_days <= 0:
        raise ValidationError("interval days must be positive")
    store.insert_audited(
        actor,
        "surveillance_programme",
        cleaned,
        f"name={name.strip()} kind={kind}",
        "surveillance_programmes",
        {
            "code": cleaned,
            "name": clean_text(name, "programme name"),
            "kind": kind,
            "interval_days": interval_days,
            "status": "active",
            "notes": notes.strip(),
        },
        "surveillance programme",
    )
    return get_programme(store, cleaned)


def _decorate(store: Store, rows: Rows) -> Rows:
    store.attach_children(
        rows, "surveillance_enrolments", "programme_id", "enrolments", "enrolled_on, code"
    )
    for row in rows:
        enrolments = row["enrolments"]
        row["enrolled"] = sum(1 for e in enrolments if e["status"] == "active")
        row["enrolments_count"] = len(enrolments)
    return rows


def get_programme(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(
        "SELECT * FROM surveillance_programmes WHERE code = ?",
        code,
        "surveillance programme",
        "programme code",
    )
    return _decorate(store, [row])[0]


def list_programmes(store: Store, kind: str | None = None, status: str | None = None) -> Rows:
    rows = store.filtered(
        "SELECT * FROM surveillance_programmes",
        [
            specs.member_filter("kind = ?", kind, specs.SURVEILLANCE_KINDS, "kind"),
            specs.member_filter("status = ?", status, specs.SURVEILLANCE_STATUSES, "status"),
        ],
        "kind, name, code",
    )
    return _decorate(store, rows)


# Active, paused, closed; closed is terminal.
set_programme_status = transitions.status_setter(
    "surveillance_programme", "surveillance_programmes",
    "surveillance programme", get_programme, specs.SURVEILLANCE_STATUSES,
    final=("closed",), final_suffix="; status is final",
    action="surveillance_programme_status", allow_noop=True,
    detail_arrow=True,
)  # fmt: skip


def enrol(
    store: Store,
    actor: str | None,
    code: str,
    programme_code: str,
    employee_code: str,
    enrolled_on: str | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """Enrol one employee code on an active programme, once."""
    cleaned = clean_code(code, "enrolment code")
    programme = get_programme(store, programme_code)
    if programme["status"] != "active":
        raise ConflictError(f"programme {programme['code']} is {programme['status']}")
    employee = clean_text(employee_code, "employee code")
    existing = [
        e
        for e in programme["enrolments"]
        if e["employee_code"] == employee and e["status"] == "active"
    ]
    if existing:
        raise ConflictError(f"employee {employee} is already enrolled on {programme['code']}")
    store.insert_audited(
        actor,
        "surveillance_enrolment",
        cleaned,
        f"programme={programme['code']} employee={employee}",
        "surveillance_enrolments",
        {
            "code": cleaned,
            "programme_id": programme["id"],
            "employee_code": employee,
            "enrolled_on": date_or_today(enrolled_on, "enrolled date"),
            "status": "active",
            "notes": notes.strip(),
        },
        "surveillance enrolment",
    )
    return get_programme(store, str(programme["code"]))


def first_due(programme: dict[str, Any], enrolled_on: str) -> str:
    """The first test due date for a new enrolment."""
    return due_after(enrolled_on, int(programme["interval_days"]))

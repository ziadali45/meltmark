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


def _enrolment(store: Store, code: str) -> dict[str, Any]:
    return store.by_code(
        "SELECT * FROM surveillance_enrolments WHERE code = ?",
        code,
        "surveillance enrolment",
        "enrolment code",
    )


def record_test(
    store: Store,
    actor: str | None,
    code: str,
    enrolment_code: str,
    result: str,
    tested_on: str | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """Record one test; refer opens a referral due in 30 days."""
    cleaned = clean_code(code, "test code")
    if result not in specs.SURVEILLANCE_RESULTS:
        raise ValidationError(f"result must be one of {', '.join(specs.SURVEILLANCE_RESULTS)}")
    enrolment = _enrolment(store, enrolment_code)
    if enrolment["status"] != "active":
        raise ConflictError(f"enrolment {enrolment['code']} is {enrolment['status']}")
    programme = store.rows(
        "SELECT * FROM surveillance_programmes WHERE id = ?",
        (enrolment["programme_id"],),
    )[0]
    when = date_or_today(tested_on, "tested date")
    next_due = due_after(when, int(programme["interval_days"]))
    test_id = store.insert_audited(
        actor,
        "surveillance_test",
        cleaned,
        f"enrolment={enrolment['code']} result={result}",
        "surveillance_tests",
        {
            "code": cleaned,
            "enrolment_id": enrolment["id"],
            "tested_on": when,
            "result": result,
            "next_due_on": next_due,
            "notes": notes.strip(),
        },
        "surveillance test",
    )
    if result == "refer":
        store.insert_audited(
            actor,
            "surveillance_referral",
            f"{cleaned}-REF",
            f"test={cleaned} employee={enrolment['employee_code']}",
            "surveillance_referrals",
            {
                "code": f"{cleaned}-REF",
                "test_id": test_id,
                "opened_on": when,
                "due_on": due_after(when, 30),
                "status": "open",
                "closed_on": None,
                "notes": "",
            },
            "surveillance referral",
        )
    return get_programme(store, str(programme["code"]))


def close_referral(
    store: Store,
    actor: str | None,
    referral_code: str,
    status: str = "closed",
    closed_on: str | None = None,
) -> dict[str, Any]:
    """Book or close one referral; closed is final."""
    if status not in specs.REFERRAL_STATUSES or status == "open":
        raise ValidationError("referral status must be booked or closed")
    referral = store.by_code(
        "SELECT * FROM surveillance_referrals WHERE code = ?",
        referral_code,
        "surveillance referral",
        "referral code",
    )
    if referral["status"] == "closed":
        raise ConflictError(f"referral {referral['code']} is closed; status is final")
    when = date_or_today(closed_on, "closed date") if status == "closed" else None
    with store.audited(
        actor, "surveillance_referral_status", "surveillance_referral", str(referral["code"])
    ) as entry:
        entry.detail = f"{referral['status']}->{status}"
        store.conn.execute(
            "UPDATE surveillance_referrals SET status = ?, closed_on = ? WHERE id = ?",
            (status, when, referral["id"]),
        )
    rows = store.rows(
        "SELECT p.code FROM surveillance_programmes p "
        "JOIN surveillance_enrolments e ON e.programme_id = p.id "
        "JOIN surveillance_tests t ON t.enrolment_id = e.id "
        "JOIN surveillance_referrals r ON r.test_id = t.id WHERE r.code = ?",
        (referral["code"],),
    )
    return get_programme(store, str(rows[0]["code"]))

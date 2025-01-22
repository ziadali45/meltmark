"""Hot-work permits: welding, cutting, grinding and torch heating
outside the designated hot-work area run under a permit that is
valid for one day and a stated number of minutes.

Work starts only when every required check has passed on the
permit. Closing records when the work ended and when the fire
watch stood down; the watch must cover at least thirty minutes
after the work, because most hot-work fires declare themselves
after the arc is off."""

from typing import Any

from meltmark import specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Rows, Store
from meltmark.units import clean_code, clean_text, date_or_today


def issue_permit(
    store: Store,
    actor: str | None,
    code: str,
    area: str,
    work_kind: str,
    valid_minutes: int = 480,
    location: str = "",
    fire_watch: str = "",
    valid_on: str | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """Issue a hot-work permit for one area and day."""
    cleaned = clean_code(code, "permit code")
    place = clean_text(area, "area")
    kind = specs.check_member(work_kind, specs.HOT_WORK_KINDS, "work kind")
    if not 15 <= valid_minutes <= 1440:
        raise ValidationError(f"valid minutes must be 15..1440, got {valid_minutes}")
    day = date_or_today(valid_on, "valid on")
    store.insert_audited(
        actor,
        "hot_work_permit",
        cleaned,
        f"area={place} kind={kind} valid={day}",
        "hot_work_permits",
        {
            "code": cleaned,
            "area": place,
            "location": location.strip(),
            "work_kind": kind,
            "valid_on": day,
            "valid_minutes": valid_minutes,
            "status": "issued",
            "fire_watch": fire_watch.strip(),
            "notes": notes.strip(),
        },
        "hot-work permit",
    )
    return get_permit(store, cleaned)


def _with_checks(store: Store, rows: Rows) -> Rows:
    store.attach_children(rows, "hot_work_checks", "permit_id", "checks", "check_kind")
    for row in rows:
        passed = {c["check_kind"] for c in row["checks"] if c["result"] == "pass"}
        failed = [c["check_kind"] for c in row["checks"] if c["result"] == "fail"]
        row["missing_checks"] = [kind for kind in specs.HOT_WORK_CHECKS if kind not in passed]
        row["failed_checks"] = failed
        row["ready_to_start"] = not row["missing_checks"] and not failed
    return rows


def get_permit(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(
        "SELECT * FROM hot_work_permits WHERE code = ?", code, "hot-work permit", "permit code"
    )
    return _with_checks(store, [row])[0]


def list_permits(store: Store, area: str | None = None, status: str | None = None) -> Rows:
    rows = store.filtered(
        "SELECT * FROM hot_work_permits",
        [
            ("area = ?", area.strip() if area else None),
            specs.member_filter("status = ?", status, specs.HOT_WORK_STATUSES, "status"),
        ],
        "valid_on DESC, code",
    )
    return _with_checks(store, rows)


def record_check(
    store: Store,
    actor: str | None,
    code: str,
    permit_code: str,
    check_kind: str,
    result: str,
    checked_by: str,
) -> dict[str, Any]:
    """Record one required check on an issued permit. A failed check
    can be re-recorded after the hazard is fixed; the row updates
    in place so the permit shows the latest state of each check."""
    cleaned = clean_code(code, "check code")
    kind = specs.check_member(check_kind, specs.HOT_WORK_CHECKS, "check kind")
    outcome = specs.check_member(result, specs.HOT_WORK_CHECK_RESULTS, "result")
    person = clean_text(checked_by, "checked by")
    with store.audited(actor, "record_check", "hot_work_permit", permit_code) as entry:
        permit = get_permit(store, permit_code)
        entry.code = permit["code"]
        if permit["status"] != "issued":
            raise ConflictError(
                f"permit {permit['code']} is {permit['status']}; checks precede the work"
            )
        entry.detail = f"check={kind} result={outcome} by={person}"
        existing = [c for c in permit["checks"] if c["check_kind"] == kind]
        if existing:
            store.conn.execute(
                "UPDATE hot_work_checks SET result = ?, checked_by = ? WHERE id = ?",
                (outcome, person, existing[0]["id"]),
            )
        else:
            store.insert_audited_row(
                entry,
                "hot_work_checks",
                {
                    "code": cleaned,
                    "permit_id": permit["id"],
                    "check_kind": kind,
                    "result": outcome,
                    "checked_by": person,
                },
                "hot-work check",
                cleaned,
            )
    return get_permit(store, permit_code)

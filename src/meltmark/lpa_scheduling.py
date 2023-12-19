"""Layered process audit scheduling on top of recorded checks: each
layer/area pair has a frequency and a next-due date, completing a
check advances the schedule and records whether it was on time, and
overdue beyond the grace window escalates. The question bank keeps
the standard questions per layer and area."""

from datetime import timedelta
from typing import Any

from meltmark import specs
from meltmark.errors import ConflictError
from meltmark.store import Store, utc_now
from meltmark.units import clean_code, clean_text, parse_date, require_positive


def set_schedule(
    store: Store,
    actor: str | None,
    code: str,
    layer: str,
    area: str,
    frequency_days: int,
    next_due_on: str,
    auditor_role: str = "",
) -> dict[str, Any]:
    checked_layer = specs.check_member(layer, specs.LPA_LAYERS, "lpa layer")
    checked_area = specs.check_member(area, specs.AUDIT_AREAS, "audit area")
    require_positive(frequency_days, "audit frequency")
    due = parse_date(next_due_on, "next due").isoformat()
    cleaned = clean_code(code, "lpa schedule code")
    with store.audited(actor, "set_schedule", "lpa_schedule", cleaned) as entry:
        entry.detail = f"layer={checked_layer} area={checked_area} every={frequency_days}d"
        existing = store.one(
            "SELECT id FROM lpa_schedules WHERE layer = ? AND area = ?",
            (checked_layer, checked_area),
        )
        if existing is not None:
            store.conn.execute(
                "UPDATE lpa_schedules SET code = ?, frequency_days = ?, "
                "auditor_role = ?, next_due_on = ?, active = 1 WHERE id = ?",
                (cleaned, frequency_days, auditor_role.strip(), due, existing["id"]),
            )
        else:
            store.insert_audited_row(
                entry,
                "lpa_schedules",
                {
                    "code": cleaned,
                    "layer": checked_layer,
                    "area": checked_area,
                    "frequency_days": frequency_days,
                    "auditor_role": auditor_role.strip(),
                    "next_due_on": due,
                },
                "lpa schedule",
                cleaned,
            )
    return get_schedule(store, cleaned)


def get_schedule(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(
        "SELECT * FROM lpa_schedules WHERE code = ?", code, "lpa schedule",
        "lpa schedule code",
    )  # fmt: skip
    row["completions"] = store.rows(
        "SELECT * FROM lpa_completions WHERE schedule_id = ? ORDER BY completed_on, code",
        (row["id"],),
    )
    return row


def deactivate_schedule(store: Store, actor: str | None, code: str) -> dict[str, Any]:
    with store.audited(actor, "deactivate", "lpa_schedule", code) as entry:
        schedule = get_schedule(store, code)
        entry.code = schedule["code"]
        if not schedule["active"]:
            raise ConflictError(f"lpa schedule {schedule['code']} is already inactive")
        store.conn.execute("UPDATE lpa_schedules SET active = 0 WHERE id = ?", (schedule["id"],))
    return get_schedule(store, code)


def add_question(
    store: Store, actor: str | None, code: str, layer: str, question: str, area: str = ""
) -> dict[str, Any]:
    checked_layer = specs.check_member(layer, specs.LPA_LAYERS, "lpa layer")
    checked_area = specs.check_member(area, specs.AUDIT_AREAS, "audit area") if area else ""
    cleaned = clean_code(code, "lpa question code")
    store.insert_audited(
        actor,
        "lpa_question",
        cleaned,
        f"layer={checked_layer} area={checked_area}",
        "lpa_questions",
        {
            "code": cleaned,
            "layer": checked_layer,
            "area": checked_area,
            "question": clean_text(question, "question"),
        },
        "lpa question",
    )
    return store.by_code(
        "SELECT * FROM lpa_questions WHERE code = ?", cleaned, "lpa question",
        "lpa question code",
    )  # fmt: skip


def list_questions(
    store: Store, layer: str | None = None, area: str | None = None
) -> list[dict[str, Any]]:
    return store.filtered(
        "SELECT * FROM lpa_questions",
        [
            specs.member_filter("layer = ?", layer, specs.LPA_LAYERS, "lpa layer"),
            specs.member_filter("area = ?", area, specs.AUDIT_AREAS, "audit area"),
            ("active = ?", 1),
        ],
        "layer, area, code",
    )


def complete_schedule(
    store: Store,
    actor: str | None,
    code: str,
    schedule_code: str,
    completed_on: str | None = None,
    check_code: str = "",
) -> dict[str, Any]:
    """Record a completion against the current due date and advance
    the schedule by its frequency from the completion date."""
    stamp = (
        parse_date(completed_on, "completed on")
        if completed_on
        else parse_date(utc_now()[:10], "today")
    )
    cleaned = clean_code(code, "lpa completion code")
    with store.audited(actor, "complete", "lpa_completion", cleaned) as entry:
        schedule = get_schedule(store, schedule_code)
        if not schedule["active"]:
            raise ConflictError(f"lpa schedule {schedule['code']} is inactive")
        due = parse_date(schedule["next_due_on"], "next due")
        on_time = 1 if stamp <= due + timedelta(days=specs.LPA_GRACE_DAYS) else 0
        entry.detail = f"schedule={schedule['code']} due={due.isoformat()} on_time={on_time}"
        store.insert_audited_row(
            entry,
            "lpa_completions",
            {
                "code": cleaned,
                "schedule_id": schedule["id"],
                "check_code": check_code.strip(),
                "completed_on": stamp.isoformat(),
                "due_on": due.isoformat(),
                "on_time": on_time,
            },
            "lpa completion",
            cleaned,
        )
        next_due = stamp + timedelta(days=int(schedule["frequency_days"]))
        store.conn.execute(
            "UPDATE lpa_schedules SET last_completed_on = ?, next_due_on = ? WHERE id = ?",
            (stamp.isoformat(), next_due.isoformat(), schedule["id"]),
        )
    return get_schedule(store, schedule_code)


def due_schedules(store: Store, as_of: str | None = None) -> list[dict[str, Any]]:
    today = parse_date(as_of, "as of") if as_of else parse_date(utc_now()[:10], "today")
    rows = store.rows(
        "SELECT * FROM lpa_schedules WHERE active = 1 AND next_due_on <= ? "
        "ORDER BY next_due_on, layer, area",
        (today.isoformat(),),
    )
    for row in rows:
        due = parse_date(row["next_due_on"], "next due")
        row["days_overdue"] = (today - due).days
        row["escalated"] = row["days_overdue"] > specs.LPA_GRACE_DAYS
    return rows


def schedule_report(store: Store, as_of: str | None = None) -> dict[str, Any]:
    today = parse_date(as_of, "as of") if as_of else parse_date(utc_now()[:10], "today")
    schedules = store.rows("SELECT * FROM lpa_schedules WHERE active = 1 ORDER BY layer, area")
    completions = store.rows("SELECT * FROM lpa_completions")
    on_time = sum(int(c["on_time"]) for c in completions)
    due = due_schedules(store, today.isoformat())
    return {
        "as_of": today.isoformat(),
        "active_schedules": len(schedules),
        "due": due,
        "escalated": [row["code"] for row in due if row["escalated"]],
        "completions": len(completions),
        "on_time_bp": on_time * 10_000 // len(completions) if completions else 0,
        "by_layer": [
            {
                "layer": layer,
                "schedules": sum(1 for s in schedules if s["layer"] == layer),
                "due": sum(1 for row in due if row["layer"] == layer),
            }
            for layer in specs.LPA_LAYERS
        ],
    }

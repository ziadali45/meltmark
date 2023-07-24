"""Process FMEA and control plans: failure modes scored on severity,
occurrence and detection, actions that must close before approval of
high-risk items, and control-plan lines that state how each
characteristic is checked and what happens when it fails.

Action priority is severity-first: severity 9-10 always needs action,
severity 7-8 with occurrence 4+ needs action, and any risk priority
number of 200+ needs action regardless of the split."""

from typing import Any

from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store, utc_now
from meltmark.units import clean_code, clean_text, parse_date


def _score(value: int, what: str) -> int:
    if not 1 <= value <= 10:
        raise ValidationError(f"{what} must be 1..10, got {value}")
    return value


def action_priority(severity: int, occurrence: int, detection: int) -> str:
    """High, medium or low action priority, severity first."""
    rpn = severity * occurrence * detection
    if severity >= 9 or (severity >= 7 and occurrence >= 4) or rpn >= 200:
        return "high"
    if severity >= 7 or rpn >= 100 or (occurrence >= 6 and detection >= 6):
        return "medium"
    return "low"


def _decorate(item: dict[str, Any]) -> dict[str, Any]:
    item["rpn"] = int(item["severity"]) * int(item["occurrence"]) * int(item["detection"])
    item["action_priority"] = action_priority(
        int(item["severity"]), int(item["occurrence"]), int(item["detection"])
    )
    if item["revised_severity"] is not None:
        item["revised_rpn"] = (
            int(item["revised_severity"])
            * int(item["revised_occurrence"])
            * int(item["revised_detection"])
        )
    else:
        item["revised_rpn"] = None
    return item


def create_study(
    store: Store,
    actor: str | None,
    code: str,
    part_number: str,
    title: str,
    revision: str = "",
    owner: str = "",
) -> dict[str, Any]:
    code = clean_code(code, "study code")
    part = clean_text(part_number, "part number")
    title = clean_text(title, "study title")
    with store.audited(actor, "create", "fmea_study", code) as entry:
        entry.detail = f"{part} {title}"
        store.insert_unique(
            "INSERT INTO fmea_studies (code, part_number, revision, title, owner, "
            "actor, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (code, part, revision.strip().upper(), title, owner.strip(), entry.actor, utc_now()),
            "FMEA study",
            code,
        )
    return get_study(store, code)


def get_study(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(
        "SELECT * FROM fmea_studies WHERE code = ?", code, "FMEA study", "study code"
    )
    items = store.rows(
        "SELECT * FROM fmea_items WHERE study_id = ? ORDER BY severity DESC, code",
        (row["id"],),
    )
    row["items"] = [_decorate(item) for item in items]
    return row


def add_item(
    store: Store,
    actor: str | None,
    code: str,
    study_code: str,
    process_step: str,
    failure_mode: str,
    effect: str,
    cause: str,
    severity: int,
    occurrence: int,
    detection: int,
    prevention_control: str = "",
    detection_control: str = "",
    recommended_action: str = "",
    action_owner: str = "",
    action_due_on: str | None = None,
) -> dict[str, Any]:
    """Add one failure mode. A high-priority item must carry a
    recommended action with an owner and due date at entry, not as
    an afterthought."""
    code = clean_code(code, "item code")
    severity = _score(severity, "severity")
    occurrence = _score(occurrence, "occurrence")
    detection = _score(detection, "detection")
    if action_priority(severity, occurrence, detection) == "high" and not (
        recommended_action.strip() and action_owner.strip() and action_due_on
    ):
        raise ValidationError(
            "high action-priority items need a recommended action, owner and due date"
        )
    due = parse_date(action_due_on, "action due on").isoformat() if action_due_on else None
    with store.audited(actor, "fmea_item", "fmea_study", study_code) as entry:
        study = get_study(store, study_code)
        if study["status"] != "draft":
            raise ConflictError(f"study {study['code']} is {study['status']}, not draft")
        entry.code = study["code"]
        entry.detail = f"{process_step}: {failure_mode}"
        store.insert_unique(
            "INSERT INTO fmea_items (code, study_id, process_step, failure_mode, effect, "
            "cause, prevention_control, detection_control, severity, occurrence, detection, "
            "recommended_action, action_owner, action_due_on, actor, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                code, study["id"], clean_text(process_step, "process step"),
                clean_text(failure_mode, "failure mode"), clean_text(effect, "effect"),
                clean_text(cause, "cause"), prevention_control.strip(),
                detection_control.strip(), severity, occurrence, detection,
                recommended_action.strip(), action_owner.strip(), due, entry.actor, utc_now(),
            ),
            "FMEA item",
            code,
        )  # fmt: skip
    return get_item(store, code)


def get_item(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(
        "SELECT i.*, s.code AS study_code FROM fmea_items i "
        "JOIN fmea_studies s ON s.id = i.study_id WHERE i.code = ?",
        code,
        "FMEA item",
        "item code",
    )
    return _decorate(row)


def list_studies(
    store: Store, part_number: str | None = None, status: str | None = None
) -> list[dict[str, Any]]:
    from meltmark import specs

    return store.filtered(
        "SELECT * FROM fmea_studies",
        [
            ("part_number = ?", part_number.strip() if part_number else None),
            specs.member_filter("status = ?", status, specs.FMEA_STATUSES, "status"),
        ],
        "part_number, code",
    )


def close_action(
    store: Store,
    actor: str | None,
    item_code: str,
    revised_severity: int,
    revised_occurrence: int,
    revised_detection: int,
) -> dict[str, Any]:
    """Close an item's recommended action with revised scores. The
    original scores stay on record; improvement is the difference."""
    revised = (
        _score(revised_severity, "revised severity"),
        _score(revised_occurrence, "revised occurrence"),
        _score(revised_detection, "revised detection"),
    )
    with store.audited(actor, "fmea_action_close", "fmea_item", item_code) as entry:
        item = get_item(store, item_code)
        if item["action_status"] == "done":
            raise ConflictError(f"action for {item['code']} is already done")
        entry.code = item["code"]
        entry.detail = f"revised rpn {revised[0] * revised[1] * revised[2]}"
        store.conn.execute(
            "UPDATE fmea_items SET action_status = 'done', revised_severity = ?, "
            "revised_occurrence = ?, revised_detection = ? WHERE id = ?",
            (*revised, item["id"]),
        )
    return get_item(store, item_code)


def _check_approvable(record: dict[str, Any], label: str, approver: str, has_content: bool) -> None:
    """Shared approval gate for studies and control plans: draft only,
    non-empty, and never approved by its own owner."""
    if record["status"] != "draft":
        raise ConflictError(f"{label} {record['code']} is {record['status']}, not draft")
    if not has_content:
        raise ConflictError(f"an empty {label} cannot be approved")
    if record["owner"] and approver.lower() == record["owner"].lower():
        raise ConflictError(f"the {label} owner cannot approve their own {label}")


def _mark_approved(
    store: Store, table: str, record: dict[str, Any], approver: str, day: str
) -> None:
    """Approve one record and supersede the part's previous approved
    record in the same table. Table names are fixed by callers."""
    store.conn.execute(
        f"UPDATE {table} SET status = 'approved', approved_by = ?, approved_on = ? WHERE id = ?",
        (approver, day, record["id"]),
    )
    store.conn.execute(
        f"UPDATE {table} SET status = 'superseded' WHERE part_number = ? "
        "AND status = 'approved' AND id != ?",
        (record["part_number"], record["id"]),
    )


def approve_study(
    store: Store,
    actor: str | None,
    code: str,
    approved_by: str,
    approved_on: str | None = None,
) -> dict[str, Any]:
    """Approve a study. Every high-priority item must have its action
    closed or still owned with a future due date; approving over an
    overdue high-risk action is refused."""
    from meltmark.units import date_or_today

    approver = clean_text(approved_by, "approved by")
    day = date_or_today(approved_on, "approved on")
    with store.audited(actor, "approve", "fmea_study", code) as entry:
        study = get_study(store, code)
        _check_approvable(study, "study", approver, bool(study["items"]))
        overdue = [
            item["code"]
            for item in study["items"]
            if item["action_priority"] == "high"
            and item["action_status"] != "done"
            and item["action_due_on"]
            and item["action_due_on"] < day
        ]
        if overdue:
            raise ConflictError(f"overdue high-priority actions block approval: {overdue}")
        entry.code = study["code"]
        entry.detail = f"approved by {approver}"
        _mark_approved(store, "fmea_studies", study, approver, day)
    return get_study(store, code)


def fmea_report(store: Store, as_of: str | None = None) -> dict[str, Any]:
    """Open high-priority actions, overdue actions and RPN movement
    across approved and draft studies."""
    from meltmark.units import date_or_today

    day = date_or_today(as_of, "as of")
    items = [
        _decorate(row)
        for row in store.rows(
            "SELECT i.*, s.code AS study_code, s.part_number FROM fmea_items i "
            "JOIN fmea_studies s ON s.id = i.study_id ORDER BY i.code"
        )
    ]
    open_high = [
        item["code"]
        for item in items
        if item["action_priority"] == "high" and item["action_status"] != "done"
    ]
    overdue = [
        item["code"]
        for item in items
        if item["action_status"] != "done" and item["action_due_on"] and item["action_due_on"] < day
    ]
    return {
        "as_of": day,
        "studies": len(list_studies(store)),
        "items": len(items),
        "open_high_priority": open_high,
        "overdue_actions": overdue,
        "max_rpn": max((item["rpn"] for item in items), default=None),
        "rpn_reduction": sum(
            item["rpn"] - item["revised_rpn"] for item in items if item["revised_rpn"] is not None
        ),
    }


def create_control_plan(
    store: Store, actor: str | None, code: str, part_number: str,
    title: str, revision: str = "", owner: str = "",
) -> dict[str, Any]:  # fmt: skip
    code = clean_code(code, "control plan code")
    part = clean_text(part_number, "part number")
    with store.audited(actor, "create", "control_plan", code) as entry:
        entry.detail = f"{part} {title.strip()}"
        store.insert_unique(
            "INSERT INTO control_plans (code, part_number, revision, title, owner, "
            "actor, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                code, part, revision.strip().upper(), clean_text(title, "plan title"),
                owner.strip(), entry.actor, utc_now(),
            ),
            "control plan",
            code,
        )  # fmt: skip
    return get_control_plan(store, code)


def get_control_plan(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(
        "SELECT * FROM control_plans WHERE code = ?", code, "control plan", "control plan code"
    )
    row["lines"] = store.rows(
        "SELECT l.*, i.code AS fmea_item_code FROM control_plan_lines l "
        "LEFT JOIN fmea_items i ON i.id = l.fmea_item_id "
        "WHERE l.plan_id = ? ORDER BY l.process_step, l.code",
        (row["id"],),
    )
    return row


def list_control_plans(
    store: Store, part_number: str | None = None, status: str | None = None
) -> list[dict[str, Any]]:
    from meltmark import specs

    return store.filtered(
        "SELECT * FROM control_plans",
        [
            ("part_number = ?", part_number.strip() if part_number else None),
            specs.member_filter("status = ?", status, specs.CONTROL_PLAN_STATUSES, "status"),
        ],
        "part_number, code",
    )


def add_control_line(
    store: Store,
    actor: str | None,
    code: str,
    plan_code: str,
    process_step: str,
    characteristic: str,
    specification: str,
    method: str,
    sample_size: int = 1,
    frequency: str = "",
    reaction_plan: str = "stop_and_contain",
    fmea_item_code: str | None = None,
) -> dict[str, Any]:
    """Add one control line. A line may cite the FMEA item it controls,
    so coverage of high-priority failure modes can be audited."""
    from meltmark import specs
    from meltmark.units import require_positive

    code = clean_code(code, "control line code")
    method = specs.check_member(method, specs.CONTROL_METHODS, "control method")
    reaction = specs.check_member(reaction_plan, specs.REACTION_PLANS, "reaction plan")
    require_positive(sample_size, "sample size")
    with store.audited(actor, "control_line", "control_plan", plan_code) as entry:
        plan = get_control_plan(store, plan_code)
        if plan["status"] != "draft":
            raise ConflictError(f"control plan {plan['code']} is {plan['status']}, not draft")
        item_id = get_item(store, fmea_item_code)["id"] if fmea_item_code else None
        entry.code = plan["code"]
        entry.detail = f"{process_step}: {characteristic}"
        store.insert_unique(
            "INSERT INTO control_plan_lines (code, plan_id, process_step, characteristic, "
            "specification, method, sample_size, frequency, reaction_plan, fmea_item_id, "
            "actor, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                code, plan["id"], clean_text(process_step, "process step"),
                clean_text(characteristic, "characteristic"),
                clean_text(specification, "specification"), method, sample_size,
                frequency.strip(), reaction, item_id, entry.actor, utc_now(),
            ),
            "control plan line",
            code,
        )  # fmt: skip
    return get_control_plan(store, plan_code)


def approve_control_plan(
    store: Store, actor: str | None, code: str,
    approved_by: str, approved_on: str | None = None,
) -> dict[str, Any]:  # fmt: skip
    """Approve a control plan, superseding the part's previous plan.
    An empty plan, or approval by its owner, is refused."""
    from meltmark.units import date_or_today

    approver = clean_text(approved_by, "approved by")
    day = date_or_today(approved_on, "approved on")
    with store.audited(actor, "approve", "control_plan", code) as entry:
        plan = get_control_plan(store, code)
        _check_approvable(plan, "control plan", approver, bool(plan["lines"]))
        entry.code = plan["code"]
        entry.detail = f"approved by {approver}"
        _mark_approved(store, "control_plans", plan, approver, day)
    return get_control_plan(store, code)


def control_coverage(store: Store, part_number: str) -> dict[str, Any]:
    """High-priority FMEA items for a part with no control-plan line
    citing them: the gap between analysis and shop-floor control."""
    items = [
        _decorate(row)
        for row in store.rows(
            "SELECT i.* FROM fmea_items i JOIN fmea_studies s ON s.id = i.study_id "
            "WHERE s.part_number = ? AND s.status = 'approved' ORDER BY i.code",
            (part_number.strip(),),
        )
    ]
    covered = {
        int(row["fmea_item_id"])
        for row in store.rows(
            "SELECT l.fmea_item_id FROM control_plan_lines l "
            "JOIN control_plans p ON p.id = l.plan_id "
            "WHERE p.part_number = ? AND p.status = 'approved' "
            "AND l.fmea_item_id IS NOT NULL",
            (part_number.strip(),),
        )
    }
    high = [item for item in items if item["action_priority"] == "high"]
    return {
        "part_number": part_number.strip(),
        "high_priority_items": [item["code"] for item in high],
        "covered": [item["code"] for item in high if int(item["id"]) in covered],
        "uncovered": [item["code"] for item in high if int(item["id"]) not in covered],
    }

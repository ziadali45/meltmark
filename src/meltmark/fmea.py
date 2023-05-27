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

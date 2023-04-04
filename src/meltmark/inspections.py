"""Inspections of a casting lot against a plan: measured results judged
against the plan's limits, then an accept/reject decision that can only
accept when every check is recorded and passing. Each inspection carries
its lot, order, heat, mold and alloy codes, so the traceability chain
order -> heat -> mold -> lot -> inspection is one query."""

from typing import Any

from meltmark import calibration, crew, inspection_plans, lots, specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store, utc_now
from meltmark.units import clean_code, clean_text, code_filter

_SELECT = """
SELECT i.*, l.code AS lot_code, m.code AS mold_code, o.code AS order_code,
       o.part_number, h.code AS heat_code, a.code AS alloy_code,
       p.code AS plan_code, p.revision AS plan_revision
FROM inspections i
JOIN lots l ON l.id = i.lot_id
JOIN molds m ON m.id = l.mold_id
JOIN orders o ON o.id = l.order_id
JOIN alloys a ON a.id = o.alloy_id
LEFT JOIN heats h ON h.id = l.heat_id
JOIN inspection_plans p ON p.id = i.plan_id
"""


def open_inspection(
    store: Store, actor: str | None, code: str, lot_code: str, plan_code: str
) -> dict[str, Any]:
    code = clean_code(code, "inspection code")
    with store.audited(actor, "open", "inspection", code) as entry:
        lot = lots.get_lot(store, lot_code)
        plan = inspection_plans.get_plan(store, plan_code)
        entry.detail = f"lot {lot['code']} plan {plan['code']}"
        if lot["status"] == "scrapped":
            raise ConflictError(f"lot {lot['code']} is scrapped; nothing to inspect")
        if plan["status"] != "active":
            raise ConflictError(f"plan {plan['code']} is retired")
        if plan["part_number"] != lot["part_number"]:
            raise ConflictError(
                f"plan {plan['code']} is for part {plan['part_number']}, "
                f"lot {lot['code']} is part {lot['part_number']}"
            )
        if plan["alloy_code"] != lot["alloy_code"]:
            raise ConflictError(
                f"plan {plan['code']} is for alloy {plan['alloy_code']}, "
                f"lot {lot['code']} is alloy {lot['alloy_code']}"
            )
        if not plan["checks"]:
            raise ConflictError(f"plan {plan['code']} has no checks to inspect against")
        store.insert_unique(
            "INSERT INTO inspections (code, lot_id, plan_id, created_at) VALUES (?, ?, ?, ?)",
            (code, lot["id"], plan["id"], utc_now()),
            "inspection",
            code,
        )

    return get_inspection(store, code)


def get_inspection(store: Store, code: str) -> dict[str, Any]:
    inspection = store.by_code(_SELECT + " WHERE i.code = ?", code, "inspection")
    inspection["results"] = store.rows(
        "SELECT r.*, c.name AS check_name, c.kind AS check_kind, "
        "c.min_value, c.max_value, c.nominal_value "
        "FROM inspection_results r JOIN plan_checks c ON c.id = r.check_id "
        "WHERE r.inspection_id = ? ORDER BY r.id",
        (inspection["id"],),
    )
    checks = store.rows(
        "SELECT id, name FROM plan_checks WHERE plan_id = ? ORDER BY id",
        (inspection["plan_id"],),
    )
    recorded = {r["check_id"] for r in inspection["results"]}
    inspection["missing_checks"] = [c["name"] for c in checks if c["id"] not in recorded]
    inspection["failed_checks"] = [
        r["check_name"] for r in inspection["results"] if r["verdict"] == "fail"
    ]
    return inspection


def list_inspections(
    store: Store, *, status: str | None = None, lot_code: str | None = None
) -> list[dict[str, Any]]:
    return store.filtered(
        _SELECT,
        [
            specs.member_filter(
                "i.status = ?", status, specs.INSPECTION_STATUSES, "inspection status"
            ),
            code_filter("l.code = ?", lot_code, "lot code"),
        ],
        "i.code",
    )


def record_result(
    store: Store,
    actor: str | None,
    code: str,
    check_name: str,
    measured_value: int | None = None,
    verdict: str | None = None,
    note: str | None = None,
) -> dict[str, Any]:
    """Record one check result on an open inspection. Numeric checks are
    judged from the measured value against the plan limits; pass/fail
    checks take an explicit verdict. Each check records once."""
    check_name = clean_text(check_name, "check name")
    with store.audited(actor, "record_result", "inspection", code) as entry:
        inspection = get_inspection(store, code)
        if inspection["status"] != "open":
            raise ConflictError(
                f"inspection {inspection['code']} is {inspection['status']}; results are closed"
            )
        check = store.one(
            "SELECT * FROM plan_checks WHERE plan_id = ? AND name = ?",
            (inspection["plan_id"], check_name),
        )
        if check is None:
            raise ValidationError(f"plan {inspection['plan_code']} has no check named {check_name}")
        judged = _judge(check, measured_value, verdict)
        store.insert_unique(
            "INSERT INTO inspection_results "
            "(inspection_id, check_id, measured_value, verdict, note, recorded_by, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                inspection["id"],
                check["id"],
                measured_value,
                judged,
                clean_text(note, "note") if note else None,
                entry.actor,
                utc_now(),
            ),
            "inspection result",
            check_name,
        )
        entry.detail = f"{check_name}: {judged}"
    return get_inspection(store, code)


def _judge(check: dict[str, Any], measured_value: int | None, verdict: str | None) -> str:
    if check["kind"] in specs.NUMERIC_CHECK_KINDS:
        if measured_value is None:
            raise ValidationError(f"{check['kind']} check {check['name']} needs a measured value")
        if verdict is not None:
            raise ValidationError(
                f"{check['kind']} check {check['name']} is judged from its measured value"
            )
        inside = check["min_value"] <= measured_value <= check["max_value"]
        return "pass" if inside else "fail"
    if measured_value is not None:
        raise ValidationError(f"{check['kind']} check {check['name']} takes no measured value")
    if verdict is None:
        raise ValidationError(f"{check['kind']} check {check['name']} needs a pass/fail verdict")
    return specs.check_member(verdict, specs.RESULT_VERDICTS, "verdict")


def decide(
    store: Store,
    actor: str | None,
    code: str,
    decision: str,
    reason: str | None = None,
    employee_code: str | None = None,
    instrument_code: str | None = None,
) -> dict[str, Any]:
    """Accept only a complete, all-passing inspection; reject needs a
    recorded reason so the nonconformance that follows has a cause. A
    named employee must hold inspection certification level 2+ and is
    recorded as decided_by; otherwise the actor is. A named measuring
    instrument must be in calibration or sign-off is blocked."""
    if decision not in ("accepted", "rejected"):
        raise ValidationError(f"decision must be accepted or rejected, got {decision}")
    with store.audited(actor, "decide", "inspection", code) as entry:
        inspection = get_inspection(store, code)
        signer = crew.require_skill(store, employee_code, "inspection") if employee_code else None
        if instrument_code:
            calibration.require_calibrated(store, instrument_code)
        if inspection["status"] != "open":
            raise ConflictError(
                f"inspection {inspection['code']} is already {inspection['status']}"
            )
        if decision == "accepted":
            if inspection["missing_checks"]:
                raise ConflictError(
                    "cannot accept with unrecorded checks: "
                    + ", ".join(inspection["missing_checks"])
                )
            if inspection["failed_checks"]:
                raise ConflictError(
                    "cannot accept with failed checks: " + ", ".join(inspection["failed_checks"])
                )
        elif not reason or not reason.strip():
            raise ValidationError("rejecting an inspection needs a reason")
        store.conn.execute(
            "UPDATE inspections SET status = ?, decision_reason = ?, decided_at = ?, "
            "decided_by = ? WHERE id = ?",
            (
                decision,
                clean_text(reason, "decision reason") if reason else None,
                utc_now(),
                signer["code"] if signer is not None else entry.actor,
                inspection["id"],
            ),
        )
        entry.code, entry.detail = inspection["code"], decision
    return get_inspection(store, code)

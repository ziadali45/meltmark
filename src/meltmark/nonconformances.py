"""Nonconformance records: what went wrong on a lot, how serious it is,
and the disposition that closes it. An NCR may be raised from a rejected
inspection or directly against a lot; either way it carries the lot,
order, heat and alloy codes for traceability."""

from typing import Any

from meltmark import inspections, lots, specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store, utc_now
from meltmark.units import clean_code, clean_text, code_filter

_SELECT = """
SELECT n.*, l.code AS lot_code, o.code AS order_code, o.part_number,
       h.code AS heat_code, a.code AS alloy_code, i.code AS inspection_code
FROM nonconformances n
JOIN lots l ON l.id = n.lot_id
JOIN orders o ON o.id = l.order_id
JOIN alloys a ON a.id = o.alloy_id
LEFT JOIN heats h ON h.id = l.heat_id
LEFT JOIN inspections i ON i.id = n.inspection_id
"""


def raise_ncr(
    store: Store,
    actor: str | None,
    code: str,
    lot_code: str,
    reason_code: str,
    severity: str,
    description: str,
    inspection_code: str | None = None,
) -> dict[str, Any]:
    code = clean_code(code, "nonconformance code")
    reason_code = specs.check_member(reason_code, specs.REASON_CODES, "reason code")
    severity = specs.check_member(severity, specs.NCR_SEVERITIES, "severity")
    description = clean_text(description, "description")
    with store.mutation(actor) as who:
        lot = lots.get_lot(store, lot_code)
        inspection_id = None
        if inspection_code is not None:
            inspection = inspections.get_inspection(store, inspection_code)
            if inspection["lot_code"] != lot["code"]:
                raise ConflictError(
                    f"inspection {inspection['code']} is for lot {inspection['lot_code']}, "
                    f"not lot {lot['code']}"
                )
            inspection_id = inspection["id"]
        store.insert_unique(
            "INSERT INTO nonconformances "
            "(code, inspection_id, lot_id, reason_code, severity, description, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (code, inspection_id, lot["id"], reason_code, severity, description, utc_now()),
            "nonconformance",
            code,
        )
        store.audit(who, "raise", "nonconformance", code, f"{reason_code} ({severity})")
    return get_ncr(store, code)


def get_ncr(store: Store, code: str) -> dict[str, Any]:
    code = clean_code(code, "nonconformance code")
    return store.one_or_raise(_SELECT + " WHERE n.code = ?", (code,), "nonconformance", code)


def list_ncrs(
    store: Store, status: str | None = None, lot_code: str | None = None
) -> list[dict[str, Any]]:
    return store.filtered(
        _SELECT,
        [
            specs.member_filter(
                "n.status = ?", status, specs.NCR_STATUSES, "nonconformance status"
            ),
            code_filter("l.code = ?", lot_code, "lot code"),
        ],
        "n.code",
    )


def close_ncr(
    store: Store,
    actor: str | None,
    code: str,
    disposition: str,
    closure_note: str | None = None,
) -> dict[str, Any]:
    """Close an open NCR with a disposition. Use-as-is is the one decision
    that ships a known defect, so it always needs a written justification."""
    disposition = specs.check_member(disposition, specs.NCR_DISPOSITIONS, "disposition")
    if disposition == "use_as_is" and not (closure_note and closure_note.strip()):
        raise ValidationError("use-as-is disposition needs a closure note justifying it")
    with store.mutation(actor) as who:
        ncr = get_ncr(store, code)
        if ncr["status"] != "open":
            raise ConflictError(f"nonconformance {ncr['code']} is already closed")
        store.conn.execute(
            "UPDATE nonconformances SET status = 'closed', disposition = ?, closed_at = ?, "
            "closed_by = ?, closure_note = ? WHERE id = ?",
            (
                disposition,
                utc_now(),
                who,
                clean_text(closure_note, "closure note") if closure_note else None,
                ncr["id"],
            ),
        )
        store.audit(who, "close", "nonconformance", ncr["code"], disposition)
    return get_ncr(store, code)

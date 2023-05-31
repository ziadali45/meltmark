"""Packaging and labelling: pack specifications per part and customer,
packed units with unique label serials, sealing against gross-weight
limits, and label verification scans before dispatch.

A pack may not exceed its specification's units or gross weight; a
label scan that does not match the recorded serial is recorded as a
mismatch and blocks sealing until resolved."""

from typing import Any

from meltmark import specs
from meltmark.errors import ConflictError, NotFoundError, ValidationError
from meltmark.store import Store, utc_now
from meltmark.units import (
    clean_code,
    clean_text,
    date_or_today,
    require_non_negative,
    require_positive,
)


def create_pack_spec(
    store: Store,
    actor: str | None,
    code: str,
    part_number: str,
    kind: str,
    units_per_pack: int,
    customer_code: str = "",
    tare_g: int = 0,
    max_gross_g: int = 0,
    label_template: str = "",
) -> dict[str, Any]:
    code = clean_code(code, "pack spec code")
    kind = specs.check_member(kind, specs.PACKAGE_KINDS, "package kind")
    require_positive(units_per_pack, "units per pack")
    require_non_negative(tare_g, "tare weight")
    require_non_negative(max_gross_g, "max gross weight")
    with store.audited(actor, "create", "pack_spec", code) as entry:
        entry.detail = f"{part_number.strip()} {kind} x{units_per_pack}"
        store.insert_unique(
            "INSERT INTO pack_specs (code, part_number, customer_code, kind, "
            "units_per_pack, tare_g, max_gross_g, label_template, actor, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                code, clean_text(part_number, "part number"), customer_code.strip().upper(),
                kind, units_per_pack, tare_g, max_gross_g, label_template.strip(),
                entry.actor, utc_now(),
            ),
            "pack spec",
            code,
        )  # fmt: skip
    return get_pack_spec(store, code)


def get_pack_spec(store: Store, code: str) -> dict[str, Any]:
    return store.by_code(
        "SELECT * FROM pack_specs WHERE code = ?", code, "pack spec", "pack spec code"
    )


def list_pack_specs(
    store: Store, part_number: str | None = None, status: str | None = None
) -> list[dict[str, Any]]:
    return store.filtered(
        "SELECT * FROM pack_specs",
        [
            ("part_number = ?", part_number.strip() if part_number else None),
            ("status = ?", status.strip() if status else None),
        ],
        "part_number, code",
    )


def set_pack_spec_status(store: Store, actor: str | None, code: str, status: str) -> dict[str, Any]:
    if status not in ("active", "retired"):
        raise ValidationError(f"pack spec status must be active or retired, got {status!r}")
    with store.audited(actor, "pack_spec_status", "pack_spec", code) as entry:
        spec = get_pack_spec(store, code)
        entry.code = spec["code"]
        entry.detail = status
        store.conn.execute("UPDATE pack_specs SET status = ? WHERE id = ?", (status, spec["id"]))
    return get_pack_spec(store, code)


def pack_unit(
    store: Store,
    actor: str | None,
    code: str,
    spec_code: str,
    quantity: int,
    label_serial: str,
    lot_code: str | None = None,
    gross_g: int = 0,
    packed_on: str | None = None,
) -> dict[str, Any]:
    """Pack castings into one labelled unit against a pack spec."""
    code = clean_code(code, "packed unit code")
    serial = clean_text(label_serial, "label serial").upper()
    require_positive(quantity, "packed quantity")
    require_non_negative(gross_g, "gross weight")
    day = date_or_today(packed_on, "packed on")
    with store.audited(actor, "pack", "packed_unit", code) as entry:
        spec = get_pack_spec(store, spec_code)
        if spec["status"] != "active":
            raise ConflictError(f"pack spec {spec['code']} is {spec['status']}")
        if quantity > int(spec["units_per_pack"]):
            raise ConflictError(
                f"quantity {quantity} exceeds pack spec {spec['units_per_pack']} units"
            )
        if spec["max_gross_g"] and gross_g > int(spec["max_gross_g"]):
            raise ConflictError(
                f"gross {gross_g}g exceeds pack spec maximum {spec['max_gross_g']}g"
            )
        lot_id = None
        if lot_code:
            lot = store.one("SELECT id FROM lots WHERE code = ?", (lot_code.strip(),))
            if lot is None:
                raise NotFoundError(f"lot not found: {lot_code}")
            lot_id = int(lot["id"])
        entry.detail = f"{spec['code']} x{quantity} serial {serial}"
        store.insert_unique(
            "INSERT INTO packed_units (code, spec_id, lot_id, quantity, gross_g, "
            "label_serial, packed_on, actor, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (code, spec["id"], lot_id, quantity, gross_g, serial, day, entry.actor, utc_now()),
            "packed unit",
            code,
        )
    return get_packed_unit(store, code)


def get_packed_unit(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(
        "SELECT u.*, s.code AS spec_code, s.part_number, s.kind, l.code AS lot_code "
        "FROM packed_units u JOIN pack_specs s ON s.id = u.spec_id "
        "LEFT JOIN lots l ON l.id = u.lot_id WHERE u.code = ?",
        code,
        "packed unit",
        "packed unit code",
    )
    row["label_checks"] = store.rows(
        "SELECT * FROM label_checks WHERE packed_unit_id = ? ORDER BY checked_on, id",
        (row["id"],),
    )
    return row


def list_packed_units(
    store: Store, status: str | None = None, lot_code: str | None = None
) -> list[dict[str, Any]]:
    rows = store.filtered(
        "SELECT u.code FROM packed_units u LEFT JOIN lots l ON l.id = u.lot_id",
        [
            specs.member_filter("u.status = ?", status, specs.PACK_STATUSES, "status"),
            ("l.code = ?", lot_code.strip() if lot_code else None),
        ],
        "u.packed_on, u.code",
    )
    return [get_packed_unit(store, row["code"]) for row in rows]


def _label_verdict(unit: dict[str, Any], scanned: str, result: str | None) -> str:
    """Judge a scan: an explicit result wins, otherwise the scanned
    serial must equal the recorded label serial to match."""
    verdict = result or ("match" if scanned == unit["label_serial"] else "mismatch")
    return specs.check_member(verdict, specs.LABEL_RESULTS, "label result")


def check_label(
    store: Store,
    actor: str | None,
    code: str,
    packed_unit_code: str,
    scanned_serial: str = "",
    result: str | None = None,
    checked_by: str = "",
    checked_on: str | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """Record a label verification scan. Without an explicit result
    the scan is judged against the recorded serial: equal is a match,
    anything else a mismatch that must be resolved before sealing."""
    code = clean_code(code, "label check code")
    scanned = scanned_serial.strip().upper()
    day = date_or_today(checked_on, "checked on")
    with store.audited(actor, "label_check", "packed_unit", packed_unit_code) as entry:
        unit = get_packed_unit(store, packed_unit_code)
        verdict = _label_verdict(unit, scanned, result)
        entry.code = unit["code"]
        entry.detail = f"label {verdict}"
        store.insert_unique(
            "INSERT INTO label_checks (code, packed_unit_id, result, scanned_serial, "
            "checked_by, checked_on, notes, actor, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                code, unit["id"], verdict, scanned, checked_by.strip(), day,
                notes.strip(), entry.actor, utc_now(),
            ),
            "label check",
            code,
        )  # fmt: skip
    return store.by_code(
        "SELECT c.*, u.code AS packed_unit_code FROM label_checks c "
        "JOIN packed_units u ON u.id = c.packed_unit_id WHERE c.code = ?",
        code,
        "label check",
        "label check code",
    )


def _require_status(unit: dict[str, Any], expected: str) -> None:
    if unit["status"] != expected:
        raise ConflictError(f"packed unit {unit['code']} is {unit['status']}, not {expected}")


def seal_unit(store: Store, actor: str | None, code: str) -> dict[str, Any]:
    """Seal a packed unit for dispatch. The latest label check must
    be a match; an unchecked or mismatched label cannot seal."""
    with store.audited(actor, "seal", "packed_unit", code) as entry:
        unit = get_packed_unit(store, code)
        _require_status(unit, "open")
        checks = unit["label_checks"]
        if not checks or checks[-1]["result"] != "match":
            raise ConflictError(
                f"packed unit {unit['code']} has no matching label check; cannot seal"
            )
        entry.code = unit["code"]
        entry.detail = f"sealed serial {unit['label_serial']}"
        store.conn.execute("UPDATE packed_units SET status = 'sealed' WHERE id = ?", (unit["id"],))
    return get_packed_unit(store, code)


def dispatch_unit(store: Store, actor: str | None, code: str, shipment_code: str) -> dict[str, Any]:
    """Dispatch a sealed unit against a shipment code."""
    shipment = clean_text(shipment_code, "shipment code").upper()
    with store.audited(actor, "dispatch_pack", "packed_unit", code) as entry:
        unit = get_packed_unit(store, code)
        _require_status(unit, "sealed")
        entry.code = unit["code"]
        entry.detail = f"dispatched on {shipment}"
        store.conn.execute(
            "UPDATE packed_units SET status = 'dispatched', shipment_code = ? WHERE id = ?",
            (shipment, unit["id"]),
        )
    return get_packed_unit(store, code)


def packaging_report(store: Store) -> dict[str, Any]:
    """Packed units by status, label-check outcomes and units packed
    but not yet sealed or dispatched."""
    units = list_packed_units(store)
    checks = store.rows(
        "SELECT result, COUNT(*) AS checks FROM label_checks GROUP BY result ORDER BY result"
    )
    by_status: dict[str, int] = {}
    for unit in units:
        status = str(unit["status"])
        by_status[status] = by_status.get(status, 0) + 1
    mismatched = [
        unit["code"]
        for unit in units
        if unit["label_checks"] and unit["label_checks"][-1]["result"] != "match"
    ]
    return {
        "units_total": len(units),
        "by_status": by_status,
        "units_packed": sum(int(unit["quantity"]) for unit in units),
        "label_checks": {row["result"]: int(row["checks"]) for row in checks},
        "unsealed": [unit["code"] for unit in units if unit["status"] == "open"],
        "awaiting_dispatch": [unit["code"] for unit in units if unit["status"] == "sealed"],
        "label_mismatched": mismatched,
    }

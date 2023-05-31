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

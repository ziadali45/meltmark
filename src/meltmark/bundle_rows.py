"""Shared bundle-row validation and recorded-state insertion.

Import restores recorded state by business code: references are resolved
to row ids here, vocabulary and field shapes are checked loudly, and no
section re-implements that plumbing. Table names come from the closed
mapping below, never from bundle content."""

import sqlite3
from typing import Any

from meltmark.errors import ConflictError, NotFoundError, ValidationError
from meltmark.store import Store

TABLES = {
    "alloy": "alloys",
    "customer": "customers",
    "tooling": "tooling",
    "furnace": "furnaces",
    "order": "orders",
    "heat": "heats",
    "ladle": "ladles",
    "mold": "molds",
    "core": "cores",
    "pour": "pours",
    "lot": "lots",
    "treatment_unit": "treatment_units",
    "treatment_cycle": "treatment_cycles",
    "inspection_plan": "inspection_plans",
    "inspection": "inspections",
    "nonconformance": "nonconformances",
    "material_lot": "material_lots",
    "maintenance_plan": "maintenance_plans",
    "work_order": "work_orders",
    "pour_mold": "pour_molds",
    "pour_reading": "pour_readings",
    "return_consumption": "return_consumptions",
    "route_step": "route_steps",
    "plan_check": "plan_checks",
    "inspection_result": "inspection_results",
    "meter_reading": "meter_readings",
    "energy_entry": "energy_entries",
    "relining_record": "relining_records",
    "audit_entry": "audit",
}


def row(value: Any, section: str, index: int, fields: set[str]) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ValidationError(f"{section}[{index}] must be an object")
    unknown = set(value) - fields
    if unknown:
        raise ValidationError(f"{section}[{index}] has unknown fields: {sorted(unknown)}")
    return value


def text(data: dict[str, Any], field: str) -> str:
    value = data.get(field)
    if not isinstance(value, str):
        raise ValidationError(f"field {field} must be text, got {value!r}")
    return value


def integer(data: dict[str, Any], field: str) -> int:
    value = data.get(field)
    if not isinstance(value, int) or isinstance(value, bool):
        raise ValidationError(f"field {field} must be an integer, got {value!r}")
    return value


def opt_int(data: dict[str, Any], field: str) -> int | None:
    return None if data.get(field) is None else integer(data, field)


def opt_text(data: dict[str, Any], field: str) -> str | None:
    return None if data.get(field) is None else text(data, field)


def nested(data: dict[str, Any], field: str, section: str, index: int) -> list[Any]:
    value = data.get(field, [])
    if not isinstance(value, list):
        raise ValidationError(f"{section}[{index}].{field} must be a list")
    return value


def resolve(store: Store, what: str, code: str | None) -> int | None:
    """Business code -> row id, or None for an absent optional reference."""
    if code is None:
        return None
    found = store.one(f"SELECT id FROM {TABLES[what]} WHERE code = ?", (code,))
    if found is None:
        raise NotFoundError(f"{what} not found: {code}")
    return int(found["id"])


def insert_recorded(
    store: Store, what: str, values: dict[str, Any], code: str | None = None
) -> int:
    """Insert one recorded row. Column names are fixed by the caller in
    code; only values come from the bundle and they stay bound."""
    columns = ", ".join(values)
    marks = ", ".join("?" for _ in values)
    try:
        cursor = store.conn.execute(
            f"INSERT INTO {TABLES[what]} ({columns}) VALUES ({marks})",
            tuple(values.values()),
        )
    except sqlite3.IntegrityError as exc:
        raise ConflictError(f"{what} code already exists: {code}") from exc
    return int(cursor.lastrowid or 0)

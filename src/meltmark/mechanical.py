"""Mechanical test batches: tensile, impact, hardness, bend and
fatigue specimens grouped by heat or part, judged against the minima
recorded with each specimen.

A specimen verdict is derived when it is recorded: any measured value
below its stated minimum fails it, and a specimen with no measured
value at all is refused rather than passed by default. Completing a
batch derives its result from specimen verdicts, so a batch cannot
pass over a failed specimen."""

from typing import Any

from meltmark import specs
from meltmark.errors import NotFoundError, ValidationError
from meltmark.store import Rows, Store, utc_now
from meltmark.units import clean_code, date_or_today

_SELECT = (
    "SELECT b.*, h.code AS heat_code FROM mech_test_batches b LEFT JOIN heats h ON h.id = b.heat_id"
)


def create_batch(
    store: Store,
    actor: str | None,
    code: str,
    tested_on: str | None = None,
    heat_code: str | None = None,
    part_number: str = "",
    alloy_code: str = "",
    standard: str = "",
    lab: str = "",
    notes: str = "",
) -> dict[str, Any]:
    """Open a mechanical test batch for a heat, a part, or both."""
    cleaned = clean_code(code, "batch code")
    if not heat_code and not part_number.strip():
        raise ValidationError("a test batch needs a heat or a part number")
    day = date_or_today(tested_on, "tested on")
    with store.audited(actor, "create", "mech_test_batch", cleaned) as entry:
        heat_id = None
        if heat_code:
            heat = store.one("SELECT id FROM heats WHERE code = ?", (heat_code.strip(),))
            if heat is None:
                raise NotFoundError(f"heat not found: {heat_code}")
            heat_id = int(heat["id"])
        entry.detail = f"heat={heat_code or '-'} part={part_number.strip() or '-'}"
        store.insert_unique(
            "INSERT INTO mech_test_batches (code, heat_id, part_number, alloy_code, "
            "standard, lab, tested_on, notes, actor, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                cleaned,
                heat_id,
                part_number.strip(),
                alloy_code.strip(),
                standard.strip(),
                lab.strip(),
                day,
                notes.strip(),
                entry.actor,
                utc_now(),
            ),
            "mech test batch",
            cleaned,
        )
    return get_batch(store, cleaned)


def _decorate(store: Store, rows: Rows) -> Rows:
    store.attach_children(rows, "mech_specimens", "batch_id", "specimens", "code")
    for row in rows:
        row["specimen_count"] = len(row["specimens"])
        row["failed_count"] = sum(1 for item in row["specimens"] if item["verdict"] == "fail")
        tensile = [int(item["tensile_mpa"]) for item in row["specimens"] if item["tensile_mpa"]]
        row["min_tensile_mpa"] = min(tensile) if tensile else None
    return rows


def get_batch(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(_SELECT + " WHERE b.code = ?", code, "mech test batch", "batch code")
    return _decorate(store, [row])[0]


def list_batches(store: Store, heat_code: str | None = None, status: str | None = None) -> Rows:
    rows = store.filtered(
        _SELECT,
        [
            ("h.code = ?", heat_code.strip() if heat_code else None),
            specs.member_filter("b.status = ?", status, specs.MECH_BATCH_STATUSES, "status"),
        ],
        "b.tested_on DESC, b.code",
    )
    return _decorate(store, rows)


def _verdict(
    tensile_mpa: int | None,
    yield_mpa: int | None,
    elongation_bp: int | None,
    min_tensile_mpa: int,
    min_yield_mpa: int,
    min_elongation_bp: int,
) -> str:
    checks = (
        (tensile_mpa, min_tensile_mpa),
        (yield_mpa, min_yield_mpa),
        (elongation_bp, min_elongation_bp),
    )
    for measured, minimum in checks:
        if minimum and (measured is None or measured < minimum):
            return "fail"
    return "pass"

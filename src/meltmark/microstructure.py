"""Microstructure examination: polished samples rated field by field
for graphite form, size and nodularity, with ferrite and pearlite
matrix fractions in basis points.

Rating a sample averages its fields exactly and judges the averages
against the targets recorded when the sample was prepared: mean
nodularity at or above target and mean ferrite inside its window.
The verdict is derived, never typed, and a sample with no fields
cannot be rated."""

from typing import Any

from meltmark import specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Rows, Store, utc_now
from meltmark.units import clean_code, date_or_today

_SELECT = (
    "SELECT s.*, h.code AS heat_code FROM micro_samples s LEFT JOIN heats h ON h.id = s.heat_id"
)


def _bp(value: int, label: str) -> int:
    if not 0 <= value <= 10_000:
        raise ValidationError(f"{label} must be 0..10000 bp, got {value}")
    return value


def create_sample(
    store: Store,
    actor: str | None,
    code: str,
    prepared_on: str | None = None,
    heat_code: str | None = None,
    part_number: str = "",
    alloy_code: str = "",
    location: str = "",
    etchant: str = "nital",
    target_nodularity_bp: int = 0,
    ferrite_min_bp: int = 0,
    ferrite_max_bp: int = 10_000,
    notes: str = "",
) -> dict[str, Any]:
    """Prepare a sample with the targets its rating will be judged by."""
    cleaned = clean_code(code, "sample code")
    if not heat_code and not part_number.strip():
        raise ValidationError("a microstructure sample needs a heat or a part number")
    chosen_etchant = specs.check_member(etchant, specs.ETCHANTS, "etchant")
    _bp(target_nodularity_bp, "target nodularity")
    _bp(ferrite_min_bp, "ferrite minimum")
    _bp(ferrite_max_bp, "ferrite maximum")
    if ferrite_min_bp > ferrite_max_bp:
        raise ValidationError("ferrite minimum is above the ferrite maximum")
    day = date_or_today(prepared_on, "prepared on")
    with store.audited(actor, "create", "micro_sample", cleaned) as entry:
        heat_id = store.resolve_code("heats", heat_code, "heat") if heat_code else None
        entry.detail = f"heat={heat_code or '-'} part={part_number.strip() or '-'}"
        store.insert_unique(
            "INSERT INTO micro_samples (code, heat_id, part_number, alloy_code, "
            "location, etchant, prepared_on, target_nodularity_bp, ferrite_min_bp, "
            "ferrite_max_bp, notes, actor, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                cleaned,
                heat_id,
                part_number.strip(),
                alloy_code.strip(),
                location.strip(),
                chosen_etchant,
                day,
                target_nodularity_bp,
                ferrite_min_bp,
                ferrite_max_bp,
                notes.strip(),
                entry.actor,
                utc_now(),
            ),
            "micro sample",
            cleaned,
        )
    return get_sample(store, cleaned)


def _decorate(store: Store, rows: Rows) -> Rows:
    store.attach_children(rows, "micro_fields", "sample_id", "fields", "code")
    for row in rows:
        fields = row["fields"]
        row["field_count"] = len(fields)
        if fields:
            row["avg_nodularity_bp"] = sum(int(f["nodularity_bp"]) for f in fields) // len(fields)
            row["avg_ferrite_bp"] = sum(int(f["ferrite_bp"]) for f in fields) // len(fields)
            row["avg_pearlite_bp"] = sum(int(f["pearlite_bp"]) for f in fields) // len(fields)
        else:
            row["avg_nodularity_bp"] = None
            row["avg_ferrite_bp"] = None
            row["avg_pearlite_bp"] = None
    return rows


def get_sample(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(_SELECT + " WHERE s.code = ?", code, "micro sample", "sample code")
    return _decorate(store, [row])[0]


def list_samples(store: Store, heat_code: str | None = None, status: str | None = None) -> Rows:
    rows = store.filtered(
        _SELECT,
        [
            ("h.code = ?", heat_code.strip() if heat_code else None),
            specs.member_filter("s.status = ?", status, specs.MICRO_SAMPLE_STATUSES, "status"),
        ],
        "s.prepared_on DESC, s.code",
    )
    return _decorate(store, rows)

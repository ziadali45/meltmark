"""Lubricant oil analysis: viscosity, water and wear metals judged
against limits recorded on each sample.

The verdict is three-level: critical when water or any wear metal
passes twice its limit or viscosity leaves its window by more than
a quarter, caution when any limit is passed at all, otherwise
normal. Exact integer comparisons only; viscosity is milli-cSt."""

from typing import Any

from meltmark import specs
from meltmark.errors import ValidationError
from meltmark.store import Rows, Store, utc_now
from meltmark.units import clean_code, clean_text, date_or_today, require_positive


def create_sample(
    store: Store,
    actor: str | None,
    code: str,
    machine_code: str,
    viscosity_milli: int,
    viscosity_min_milli: int,
    viscosity_max_milli: int,
    max_water_ppm: int,
    metal_limit_ppm: int,
    sampled_on: str | None = None,
    water_ppm: int = 0,
    notes: str = "",
) -> dict[str, Any]:
    """Open an oil sample with the limits it will be judged by."""
    cleaned = clean_code(code, "sample code")
    machine = clean_text(machine_code, "machine code")
    require_positive(viscosity_milli, "viscosity")
    require_positive(viscosity_min_milli, "viscosity minimum")
    require_positive(viscosity_max_milli, "viscosity maximum")
    require_positive(max_water_ppm, "water limit")
    require_positive(metal_limit_ppm, "metal limit")
    if viscosity_min_milli > viscosity_max_milli:
        raise ValidationError("viscosity minimum is above the viscosity maximum")
    if water_ppm < 0:
        raise ValidationError(f"water content must not be negative, got {water_ppm}")
    day = date_or_today(sampled_on, "sampled on")
    with store.audited(actor, "create", "oil_sample", cleaned) as entry:
        entry.detail = f"machine={machine} water_ppm={water_ppm}"
        store.insert_unique(
            "INSERT INTO oil_samples (code, machine_code, sampled_on, viscosity_milli, "
            "viscosity_min_milli, viscosity_max_milli, water_ppm, max_water_ppm, "
            "metal_limit_ppm, notes, actor, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                cleaned,
                machine,
                day,
                viscosity_milli,
                viscosity_min_milli,
                viscosity_max_milli,
                water_ppm,
                max_water_ppm,
                metal_limit_ppm,
                notes.strip(),
                entry.actor,
                utc_now(),
            ),
            "oil sample",
            cleaned,
        )
    return get_sample(store, cleaned)


def _decorate(store: Store, rows: Rows) -> Rows:
    store.attach_children(rows, "oil_metals", "sample_id", "metals", "metal")
    for row in rows:
        metals = row["metals"]
        row["metal_count"] = len(metals)
        row["max_metal_ppm"] = max((int(m["ppm"]) for m in metals), default=0)
        row["over_limit_metals"] = [
            str(m["metal"]) for m in metals if int(m["ppm"]) > int(row["metal_limit_ppm"])
        ]
    return rows


def get_sample(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(
        "SELECT * FROM oil_samples WHERE code = ?", code, "oil sample", "sample code"
    )
    return _decorate(store, [row])[0]


def list_samples(store: Store, machine_code: str | None = None, status: str | None = None) -> Rows:
    rows = store.filtered(
        "SELECT * FROM oil_samples",
        [
            ("machine_code = ?", machine_code.strip() if machine_code else None),
            specs.member_filter("status = ?", status, specs.OIL_SAMPLE_STATUSES, "status"),
        ],
        "sampled_on DESC, code",
    )
    return _decorate(store, rows)

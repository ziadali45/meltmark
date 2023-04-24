"""Waste and utilities: slag, dust and sand waste quantities with
their disposal route and cost, water and compressed-air usage over
explicit periods, and the environmental report that puts both
against tonnes poured and stated targets.

Mass is integer grams, utility quantity integer milli-units, money
integer cents: intensity figures are exact ratios, not estimates."""

from typing import Any

from meltmark import specs, units
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store, utc_now
from meltmark.units import clean_code, clean_text, require_non_negative, require_positive


def record_waste(
    store: Store,
    actor: str | None,
    code: str,
    stream: str,
    quantity_g: int,
    disposal_method: str,
    disposal_cost_cents: int = 0,
    contractor: str = "",
    manifest_ref: str = "",
    recorded_on: str | None = None,
) -> dict[str, Any]:
    """Record one waste consignment leaving the foundry."""
    code = clean_code(code, "waste record code")
    stream = specs.check_member(stream, specs.WASTE_STREAMS, "waste stream")
    method = specs.check_member(disposal_method, specs.DISPOSAL_METHODS, "disposal method")
    require_positive(quantity_g, "waste quantity")
    require_non_negative(disposal_cost_cents, "disposal cost")
    day = units.date_or_today(recorded_on, "recorded on")
    with store.audited(actor, "record_waste", "waste_record", code) as entry:
        entry.detail = f"{stream} {quantity_g}g via {method}"
        store.insert_unique(
            "INSERT INTO waste_records (code, stream, quantity_g, disposal_method, "
            "disposal_cost_cents, contractor, manifest_ref, recorded_on, actor, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                code, stream, quantity_g, method, disposal_cost_cents,
                contractor.strip(), manifest_ref.strip(), day, entry.actor, utc_now(),
            ),
            "waste record",
            code,
        )  # fmt: skip
    return get_waste(store, code)


def get_waste(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(
        "SELECT * FROM waste_records WHERE code = ?", code, "waste record", "waste record code"
    )
    row["cost_cents_per_tonne"] = (
        int(row["disposal_cost_cents"]) * 1_000_000 // int(row["quantity_g"])
    )
    return row


def list_waste(
    store: Store,
    stream: str | None = None,
    since: str | None = None,
    until: str | None = None,
) -> list[dict[str, Any]]:
    return store.filtered(
        "SELECT * FROM waste_records",
        [
            specs.member_filter("stream = ?", stream, specs.WASTE_STREAMS, "waste stream"),
            ("recorded_on >= ?", units.parse_date(since, "since").isoformat() if since else None),
            ("recorded_on <= ?", units.parse_date(until, "until").isoformat() if until else None),
        ],
        "recorded_on, code",
    )


def record_utility(
    store: Store,
    actor: str | None,
    code: str,
    utility: str,
    quantity_milli: int,
    unit: str,
    period_start: str,
    period_end: str,
    cost_cents: int = 0,
    meter: str = "",
) -> dict[str, Any]:
    """Record utility usage for a period. Overlapping periods for the
    same utility and meter are refused: double-counted usage would
    silently corrupt every intensity figure."""
    code = clean_code(code, "utility reading code")
    utility = specs.check_member(utility, specs.UTILITIES, "utility")
    require_non_negative(quantity_milli, "utility quantity")
    require_non_negative(cost_cents, "utility cost")
    unit = clean_text(unit, "unit")
    start = units.parse_date(period_start, "period start")
    end = units.parse_date(period_end, "period end")
    if end < start:
        raise ValidationError("utility period ends before it starts")
    with store.audited(actor, "record_utility", "utility_reading", code) as entry:
        overlap = store.one(
            "SELECT code FROM utility_readings WHERE utility = ? AND meter = ? "
            "AND period_start <= ? AND period_end >= ?",
            (utility, meter.strip(), end.isoformat(), start.isoformat()),
        )
        if overlap:
            raise ConflictError(f"utility period overlaps reading {overlap['code']} for {utility}")
        entry.detail = f"{utility} {quantity_milli} milli-{unit}"
        store.insert_unique(
            "INSERT INTO utility_readings (code, utility, quantity_milli, unit, "
            "period_start, period_end, cost_cents, meter, actor, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                code, utility, quantity_milli, unit, start.isoformat(), end.isoformat(),
                cost_cents, meter.strip(), entry.actor, utc_now(),
            ),
            "utility reading",
            code,
        )  # fmt: skip
    return get_utility(store, code)


def get_utility(store: Store, code: str) -> dict[str, Any]:
    return store.by_code(
        "SELECT * FROM utility_readings WHERE code = ?",
        code,
        "utility reading",
        "utility reading code",
    )

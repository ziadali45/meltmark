"""Instrument calibration: pyrometers, scales, spectrometers and
hardness testers, their due dates and as-found/as-left readings.

Error is exact integer milli-units of the instrument's unit. An
as-found error beyond tolerance quarantines the instrument on the
spot and opens the impact question: which heats and inspections were
judged with it since the last good calibration?"""

from datetime import timedelta
from typing import Any

from meltmark import specs, transitions
from meltmark.store import Store, utc_now
from meltmark.units import (
    as_of_date,
    clean_code,
    clean_text,
    parse_date,
    require_positive,
)


def register_instrument(
    store: Store,
    actor: str | None,
    code: str,
    name: str,
    kind: str,
    tolerance_milli: int,
    interval_days: int,
    unit: str = "",
    serial: str = "",
    location: str = "",
    last_calibrated_on: str | None = None,
) -> dict[str, Any]:
    """Register an instrument. With a last-calibration date the next
    due date is derived from the interval; without one it is due now
    and blocks sign-off until calibrated."""
    code = clean_code(code, "instrument code")
    name = clean_text(name, "instrument name")
    kind = specs.check_member(kind, specs.INSTRUMENT_KINDS, "instrument kind")
    require_positive(tolerance_milli, "tolerance")
    require_positive(interval_days, "calibration interval")
    last = parse_date(last_calibrated_on, "last calibrated on") if last_calibrated_on else None
    due = last + timedelta(days=interval_days) if last else None
    with store.audited(actor, "register", "instrument", code) as entry:
        entry.detail = f"{kind} interval={interval_days}d tolerance={tolerance_milli}"
        store.insert_unique(
            "INSERT INTO instruments (code, name, kind, serial, location, unit, "
            "tolerance_milli, interval_days, last_calibrated_on, next_due_on, actor, "
            "created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                code, name, kind, serial.strip(), location.strip(), unit.strip(),
                tolerance_milli, interval_days,
                last.isoformat() if last else None, due.isoformat() if due else None,
                entry.actor, utc_now(),
            ),
            "instrument",
            code,
        )  # fmt: skip
    return get_instrument(store, code)


def instrument_state(row: dict[str, Any], as_of: str | None = None) -> str:
    """retired/quarantined as stored; else overdue, due_soon (30 days),
    never_calibrated, or calibrated, judged against the report date."""
    if row["status"] != "active":
        return str(row["status"])
    if not row["next_due_on"]:
        return "never_calibrated"
    day = as_of_date(as_of)
    due = parse_date(row["next_due_on"], "next due on")
    if due < day:
        return "overdue"
    return "due_soon" if (due - day).days <= 30 else "calibrated"


def get_instrument(store: Store, code: str, as_of: str | None = None) -> dict[str, Any]:
    row = store.by_code(
        "SELECT * FROM instruments WHERE code = ?", code, "instrument", "instrument code"
    )
    row["state"] = instrument_state(row, as_of)
    day = as_of_date(as_of)
    row["days_overdue"] = (
        (day - parse_date(row["next_due_on"], "next due on")).days
        if row["state"] == "overdue"
        else 0
    )
    return row


def list_instruments(
    store: Store, kind: str | None = None, status: str | None = None, as_of: str | None = None
) -> list[dict[str, Any]]:
    rows = store.filtered(
        "SELECT * FROM instruments",
        [
            specs.member_filter("kind = ?", kind, specs.INSTRUMENT_KINDS, "instrument kind"),
            specs.member_filter("status = ?", status, specs.INSTRUMENT_STATUSES, "status"),
        ],
        "next_due_on IS NULL DESC, next_due_on, code",
    )
    return [get_instrument(store, row["code"], as_of) for row in rows]


def set_instrument_status(
    store: Store, actor: str | None, code: str, status: str
) -> dict[str, Any]:
    status = specs.check_member(status, specs.INSTRUMENT_STATUSES, "status")
    return transitions.change_status(
        store, actor, "instrument", code, "instruments", "instrument",
        get_instrument, status, final=("retired",),
    )  # fmt: skip

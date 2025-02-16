"""Instrument calibration: pyrometers, scales, spectrometers and
hardness testers, their due dates and as-found/as-left readings.

Error is exact integer milli-units of the instrument's unit. An
as-found error beyond tolerance quarantines the instrument on the
spot and opens the impact question: which heats and inspections were
judged with it since the last good calibration?"""

from datetime import timedelta
from typing import Any

from meltmark import specs, transitions, units
from meltmark.errors import ConflictError
from meltmark.store import Rows, Store, utc_now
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
    return _with_state(row, as_of)


def _with_state(row: dict[str, Any], as_of: str | None = None) -> dict[str, Any]:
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
) -> Rows:
    rows = store.filtered(
        "SELECT * FROM instruments",
        [
            specs.member_filter("kind = ?", kind, specs.INSTRUMENT_KINDS, "instrument kind"),
            specs.member_filter("status = ?", status, specs.INSTRUMENT_STATUSES, "status"),
        ],
        "next_due_on IS NULL DESC, next_due_on, code",
    )
    return [_with_state(row, as_of) for row in rows]


set_instrument_status = transitions.status_setter(
    "instrument", "instruments", "instrument", get_instrument,
    specs.INSTRUMENT_STATUSES, final=("retired",),
)  # fmt: skip


def record_calibration(
    store: Store,
    actor: str | None,
    code: str,
    instrument_code: str,
    reference_milli: int,
    as_found_milli: int,
    as_left_milli: int | None = None,
    calibrated_on: str | None = None,
    provider: str = "",
    certificate: str = "",
    notes: str = "",
) -> dict[str, Any]:
    """Record one calibration against a reference. As-found error
    beyond tolerance fails and quarantines the instrument; an
    adjustment that brings as-left within tolerance passes as
    'adjusted' but the as-found failure stays on record for impact
    review. Due date rolls from the calibration date."""
    code = clean_code(code, "calibration code")
    day = parse_date(units.date_or_today(calibrated_on, "calibrated on"), "calibrated on")
    left = as_found_milli if as_left_milli is None else as_left_milli
    with store.audited(actor, "calibrate", "instrument", instrument_code) as entry:
        instrument = get_instrument(store, instrument_code)
        if instrument["status"] == "retired":
            raise ConflictError(f"instrument {instrument['code']} is retired")
        tolerance = int(instrument["tolerance_milli"])
        found_error = as_found_milli - reference_milli
        left_error = left - reference_milli
        if abs(left_error) > tolerance:
            verdict = "fail"
        elif abs(found_error) > tolerance:
            verdict = "adjusted"
        else:
            verdict = "pass"
        due = day + timedelta(days=int(instrument["interval_days"]))
        entry.code = instrument["code"]
        entry.detail = f"{verdict} as-found error={found_error} due={due.isoformat()}"
        store.insert_unique(
            "INSERT INTO calibrations (code, instrument_id, calibrated_on, due_on, "
            "reference_milli, as_found_milli, as_left_milli, verdict, provider, "
            "certificate, notes, actor, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                code, instrument["id"], day.isoformat(), due.isoformat(), reference_milli,
                as_found_milli, left, verdict, provider.strip(), certificate.strip(),
                notes.strip(), entry.actor, utc_now(),
            ),
            "calibration",
            code,
        )  # fmt: skip
        store.conn.execute(
            "UPDATE instruments SET last_calibrated_on = ?, next_due_on = ?, "
            "status = CASE WHEN ? = 'fail' THEN 'quarantined' "
            "WHEN status = 'quarantined' THEN 'active' ELSE status END WHERE id = ?",
            (day.isoformat(), due.isoformat(), verdict, instrument["id"]),
        )
    return get_calibration(store, code)


_CALIBRATION_SELECT = (
    "SELECT c.*, i.code AS instrument_code, i.tolerance_milli, i.unit "
    "FROM calibrations c JOIN instruments i ON i.id = c.instrument_id"
)


def _with_errors(row: dict[str, Any]) -> dict[str, Any]:
    row["as_found_error_milli"] = int(row["as_found_milli"]) - int(row["reference_milli"])
    row["as_left_error_milli"] = int(row["as_left_milli"]) - int(row["reference_milli"])
    row["out_of_tolerance"] = abs(row["as_found_error_milli"]) > int(row["tolerance_milli"])
    return row


def get_calibration(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(
        _CALIBRATION_SELECT + " WHERE c.code = ?",
        code,
        "calibration",
        "calibration code",
    )
    return _with_errors(row)


def calibration_history(store: Store, instrument_code: str) -> list[dict[str, Any]]:
    instrument = get_instrument(store, instrument_code)
    rows = store.rows(
        _CALIBRATION_SELECT + " WHERE c.instrument_id = ? ORDER BY c.calibrated_on, c.id",
        (instrument["id"],),
    )
    return [_with_errors(row) for row in rows]


def require_calibrated(
    store: Store, instrument_code: str, as_of: str | None = None
) -> dict[str, Any]:
    """The sign-off gate: an instrument named for a measurement must
    be active and in calibration on the day. Overdue, quarantined,
    retired and never-calibrated instruments all block."""
    instrument = get_instrument(store, instrument_code, as_of)
    if instrument["state"] in ("overdue", "never_calibrated", "quarantined", "retired"):
        raise ConflictError(
            f"instrument {instrument['code']} is {instrument['state']}; sign-off with it is blocked"
        )
    return instrument


def _last_good_calibration(store: Store, instrument_id: int) -> dict[str, Any] | None:
    return store.one(
        "SELECT * FROM calibrations WHERE instrument_id = ? AND verdict = 'pass' "
        "ORDER BY calibrated_on DESC, id DESC LIMIT 1",
        (instrument_id,),
    )


def impact_report(store: Store, instrument_code: str) -> dict[str, Any]:
    """What was judged with this instrument since its last good
    calibration: heats for pyrometers/scales, spectrometer readings
    for spectrometers, decided inspections for hardness testers.
    Everything listed is suspect until reviewed, not auto-rejected."""
    instrument = get_instrument(store, instrument_code)
    good = _last_good_calibration(store, int(instrument["id"]))
    since = good["calibrated_on"] if good else "0001-01-01"
    heats = store.rows(
        "SELECT code, status, substr(created_at, 1, 10) AS created_on FROM heats "
        "WHERE substr(created_at, 1, 10) > ? ORDER BY code",
        (since,),
    )
    readings = store.rows(
        "SELECT r.code, h.code AS heat_code, substr(r.taken_at, 1, 10) AS taken_on "
        "FROM spectrometer_readings r JOIN heats h ON h.id = r.heat_id "
        "WHERE substr(r.taken_at, 1, 10) > ? ORDER BY r.code",
        (since,),
    )
    inspections = store.rows(
        "SELECT i.code, i.status, substr(i.decided_at, 1, 10) AS decided_on, "
        "l.code AS lot_code FROM inspections i JOIN lots l ON l.id = i.lot_id "
        "WHERE i.decided_at IS NOT NULL AND substr(i.decided_at, 1, 10) > ? ORDER BY i.code",
        (since,),
    )
    relevant = {
        "pyrometer": ("heats", heats),
        "thermocouple": ("heats", heats),
        "scale": ("heats", heats),
        "spectrometer": ("spectrometer_readings", readings),
        "hardness_tester": ("inspections", inspections),
    }.get(instrument["kind"], ("heats", heats))
    latest = store.one(
        "SELECT * FROM calibrations WHERE instrument_id = ? "
        "ORDER BY calibrated_on DESC, id DESC LIMIT 1",
        (instrument["id"],),
    )
    return {
        "instrument_code": instrument["code"],
        "kind": instrument["kind"],
        "state": instrument["state"],
        "last_good_calibration_on": good["calibrated_on"] if good else None,
        "latest_verdict": latest["verdict"] if latest else None,
        "suspect_since": since if good else None,
        "relevant_records": relevant[0],
        "suspect_count": len(relevant[1]),
        "suspect": relevant[1][:50],
        "heats_since": len(heats),
        "readings_since": len(readings),
        "inspections_since": len(inspections),
    }


def calibration_report(store: Store, as_of: str | None = None) -> dict[str, Any]:
    """Due picture across the instrument fleet: overdue and
    never-calibrated first, quarantined, and verdict history."""
    instruments = list_instruments(store, as_of=as_of)
    verdicts = store.rows(
        "SELECT verdict, COUNT(*) AS n FROM calibrations GROUP BY verdict ORDER BY verdict"
    )
    return {
        "as_of": as_of_date(as_of).isoformat(),
        "instruments_total": len(instruments),
        "overdue": [i["code"] for i in instruments if i["state"] == "overdue"],
        "due_soon": [i["code"] for i in instruments if i["state"] == "due_soon"],
        "never_calibrated": [i["code"] for i in instruments if i["state"] == "never_calibrated"],
        "quarantined": [i["code"] for i in instruments if i["state"] == "quarantined"],
        "calibrated": [i["code"] for i in instruments if i["state"] == "calibrated"],
        "verdicts": {row["verdict"]: int(row["n"]) for row in verdicts},
    }

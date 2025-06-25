"""Overall equipment effectiveness from shift records and downtime
events. Availability nets unplanned stops out of planned minutes,
performance compares ideal-cycle output with run time, quality is
good over total. Downtime can be recorded closed with minutes, or
opened and closed later; open events are listed, never guessed."""

from datetime import timedelta
from typing import Any

from meltmark import specs, units
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Rows, Store, utc_now
from meltmark.units import clean_code, clean_text, parse_date, require_non_negative
from meltmark.units import require_positive as require_positive


def record_shift(
    store: Store,
    actor: str | None,
    code: str,
    asset_code: str,
    shift_on: str,
    planned_minutes: int,
    ideal_cycle_seconds: int,
    total_count: int = 0,
    good_count: int = 0,
) -> dict[str, Any]:
    require_positive(planned_minutes, "planned minutes")
    require_positive(ideal_cycle_seconds, "ideal cycle")
    require_non_negative(total_count, "total count")
    require_non_negative(good_count, "good count")
    if good_count > total_count:
        raise ValidationError("good count exceeds total count")
    cleaned = clean_code(code, "shift record code")
    store.insert_audited(
        actor,
        "shift_record",
        cleaned,
        f"asset={asset_code} planned={planned_minutes} total={total_count}",
        "shift_records",
        {
            "code": cleaned,
            "asset_code": clean_text(asset_code, "asset code"),
            "shift_on": parse_date(shift_on, "shift date").isoformat(),
            "planned_minutes": planned_minutes,
            "ideal_cycle_seconds": ideal_cycle_seconds,
            "total_count": total_count,
            "good_count": good_count,
        },
        "shift record",
    )
    return get_shift(store, cleaned)


def get_shift(store: Store, code: str) -> dict[str, Any]:
    return store.by_code(
        "SELECT * FROM shift_records WHERE code = ?", code, "shift record",
        "shift record code",
    )  # fmt: skip


def record_downtime(
    store: Store,
    actor: str | None,
    code: str,
    asset_code: str,
    category: str,
    reason: str,
    started_at: str,
    ended_at: str | None = None,
    minutes: int = 0,
    note: str = "",
) -> dict[str, Any]:
    kind = specs.check_member(category, specs.DOWNTIME_CATEGORIES, "downtime category")
    why = specs.check_member(reason, specs.DOWNTIME_REASONS, "downtime reason")
    require_non_negative(minutes, "downtime minutes")
    started = units.parse_moment(started_at, "started at")
    ended = units.parse_moment(ended_at, "ended at") if ended_at else None
    if ended is not None and ended < started:
        raise ValidationError("downtime ends before it starts")
    if ended is not None and minutes == 0:
        minutes = int((ended - started).total_seconds()) // 60
    if ended is None and minutes:
        ended = started + timedelta(minutes=minutes)
    cleaned = clean_code(code, "downtime code")
    store.insert_audited(
        actor,
        "downtime_event",
        cleaned,
        f"asset={asset_code} category={kind} reason={why} minutes={minutes}",
        "downtime_events",
        {
            "code": cleaned,
            "asset_code": clean_text(asset_code, "asset code"),
            "category": kind,
            "reason": why,
            "started_at": started.isoformat(),
            "ended_at": ended.isoformat() if ended else None,
            "minutes": minutes,
            "note": note.strip(),
        },
        "downtime event",
    )
    return get_downtime(store, cleaned)


def get_downtime(store: Store, code: str) -> dict[str, Any]:
    return store.by_code(
        "SELECT * FROM downtime_events WHERE code = ?", code, "downtime event",
        "downtime code",
    )  # fmt: skip


def close_downtime(
    store: Store, actor: str | None, code: str, ended_at: str | None = None
) -> dict[str, Any]:
    ended = (
        units.parse_moment(ended_at, "ended at")
        if ended_at
        else units.parse_moment(utc_now(), "now")
    )
    with store.audited(actor, "close", "downtime_event", code) as entry:
        event = get_downtime(store, code)
        entry.code = event["code"]
        if event["ended_at"]:
            raise ConflictError(f"downtime {event['code']} is already closed")
        started = units.parse_moment(event["started_at"], "started at")
        if ended < started:
            raise ConflictError("downtime ends before it starts")
        minutes = int((ended - started).total_seconds()) // 60
        entry.detail = f"minutes={minutes}"
        store.conn.execute(
            "UPDATE downtime_events SET ended_at = ?, minutes = ? WHERE id = ?",
            (ended.isoformat(), minutes, event["id"]),
        )
    return get_downtime(store, code)


def _downtime_minutes(store: Store, asset_code: str, category: str, day: str) -> int:
    row = store.aggregate(
        "SELECT COALESCE(SUM(minutes), 0) AS minutes FROM downtime_events "
        "WHERE asset_code = ? AND category = ? AND substr(started_at, 1, 10) = ? "
        "AND ended_at IS NOT NULL",
        (asset_code, category, day),
    )
    return int(row["minutes"])


def shift_oee(store: Store, code: str) -> dict[str, Any]:
    shift = get_shift(store, code)
    unplanned = _downtime_minutes(store, shift["asset_code"], "unplanned", shift["shift_on"])
    planned_stops = _downtime_minutes(store, shift["asset_code"], "planned", shift["shift_on"])
    return _oee(shift, unplanned, planned_stops)


def _oee(shift: dict[str, Any], unplanned: int, planned_stops: int) -> dict[str, Any]:
    planned = int(shift["planned_minutes"])
    run_minutes = max(planned - unplanned, 0)
    availability_bp = run_minutes * 10_000 // planned if planned else 0
    total = int(shift["total_count"])
    good = int(shift["good_count"])
    ideal_seconds = total * int(shift["ideal_cycle_seconds"])
    performance_bp = min(ideal_seconds * 10_000 // (run_minutes * 60), 10_000) if run_minutes else 0
    quality_bp = good * 10_000 // total if total else 0
    oee_bp = availability_bp * performance_bp // 10_000 * quality_bp // 10_000
    return {
        "code": shift["code"],
        "asset_code": shift["asset_code"],
        "shift_on": shift["shift_on"],
        "planned_minutes": planned,
        "unplanned_minutes": unplanned,
        "planned_stop_minutes": planned_stops,
        "run_minutes": run_minutes,
        "availability_bp": availability_bp,
        "performance_bp": performance_bp,
        "quality_bp": quality_bp,
        "oee_bp": oee_bp,
        "total_count": total,
        "good_count": good,
    }


def list_shifts(store: Store, asset_code: str | None = None) -> Rows:
    rows = store.filtered(
        "SELECT * FROM shift_records",
        [("asset_code = ?", asset_code.strip() if asset_code else None)],
        "shift_on DESC, code",
    )
    minutes = {
        (m["asset_code"], m["category"], m["day"]): int(m["minutes"])
        for m in store.rows(
            "SELECT asset_code, category, substr(started_at, 1, 10) AS day, "
            "SUM(minutes) AS minutes FROM downtime_events "
            "WHERE ended_at IS NOT NULL GROUP BY asset_code, category, day"
        )
    }
    return [
        _oee(
            row,
            minutes.get((row["asset_code"], "unplanned", row["shift_on"]), 0),
            minutes.get((row["asset_code"], "planned", row["shift_on"]), 0),
        )
        for row in rows
    ]


def downtime_pareto(store: Store, asset_code: str | None = None) -> Rows:
    asset = asset_code.strip() if asset_code else None
    rows = store.rows(
        "SELECT reason, category, COUNT(*) AS events, SUM(minutes) AS minutes "
        "FROM downtime_events WHERE ended_at IS NOT NULL "
        "AND (? IS NULL OR asset_code = ?) "
        "GROUP BY reason, category ORDER BY minutes DESC, reason",
        (asset, asset),
    )
    total = sum(int(r["minutes"]) for r in rows)
    for row in rows:
        row["share_bp"] = int(row["minutes"]) * 10_000 // total if total else 0
    return rows


def open_downtime(store: Store) -> Rows:
    return store.rows(
        "SELECT * FROM downtime_events WHERE ended_at IS NULL ORDER BY started_at, code"
    )


def oee_report(store: Store, asset_code: str | None = None) -> dict[str, Any]:
    shifts = list_shifts(store, asset_code)
    average = sum(int(s["oee_bp"]) for s in shifts) // len(shifts) if shifts else 0
    return {
        "asset_code": asset_code,
        "shifts": shifts,
        "average_oee_bp": average,
        "downtime_pareto": downtime_pareto(store, asset_code),
        "open_downtime": open_downtime(store),
    }

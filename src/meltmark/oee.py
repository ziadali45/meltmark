"""Overall equipment effectiveness from shift records and downtime
events. Availability nets unplanned stops out of planned minutes,
performance compares ideal-cycle output with run time, quality is
good over total. Downtime can be recorded closed with minutes, or
opened and closed later; open events are listed, never guessed."""

from typing import Any

from meltmark import specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store, utc_now
from meltmark.units import (
    clean_code,
    clean_text,
    parse_date,
    parse_moment,
    require_non_negative,
    require_positive,
)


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
    started = parse_moment(started_at, "started at")
    ended = parse_moment(ended_at, "ended at") if ended_at else None
    if ended is not None and ended < started:
        raise ValidationError("downtime ends before it starts")
    if ended is not None and minutes == 0:
        minutes = int((ended - started).total_seconds()) // 60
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
    ended = parse_moment(ended_at, "ended at") if ended_at else parse_moment(utc_now(), "now")
    with store.audited(actor, "close", "downtime_event", code) as entry:
        event = get_downtime(store, code)
        entry.code = event["code"]
        if event["ended_at"]:
            raise ConflictError(f"downtime {event['code']} is already closed")
        started = parse_moment(event["started_at"], "started at")
        if ended < started:
            raise ConflictError("downtime ends before it starts")
        minutes = int((ended - started).total_seconds()) // 60
        entry.detail = f"minutes={minutes}"
        store.conn.execute(
            "UPDATE downtime_events SET ended_at = ?, minutes = ? WHERE id = ?",
            (ended.isoformat(), minutes, event["id"]),
        )
    return get_downtime(store, code)

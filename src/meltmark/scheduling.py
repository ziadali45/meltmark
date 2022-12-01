"""Production calendar: planned heats, treatment cycles, pours and
maintenance windows booked against furnaces, ovens and ladles.

One asset, one booking at a time: overlap is checked in SQL against
planned calendar entries and, for treatment units, against the cycles
themselves, so a maintenance window blocks a cycle however it was
booked. Rescheduling keeps the old window in schedule_changes with a
reason; the audit trail records who moved it."""

from typing import Any

from meltmark import assets, heats, specs, treatment
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store, utc_now
from meltmark.units import clean_code, clean_text, parse_moment

_SELECT = (
    "SELECT e.*, h.code AS heat_code, tc.code AS cycle_code, w.code AS work_order_code "
    "FROM schedule_entries e LEFT JOIN heats h ON h.id = e.heat_id "
    "LEFT JOIN treatment_cycles tc ON tc.id = e.cycle_id "
    "LEFT JOIN work_orders w ON w.id = e.work_order_id "
)


def _window(starts_at: str, ends_at: str) -> tuple[str, str]:
    start = parse_moment(starts_at, "starts at")
    end = parse_moment(ends_at, "ends at")
    if end <= start:
        raise ValidationError("schedule end must be after its start")
    return starts_at, ends_at


def check_conflicts(
    store: Store,
    asset_kind: str,
    asset_code: str,
    starts_at: str,
    ends_at: str,
    exclude_entry_id: int | None = None,
    exclude_cycle_id: int | None = None,
) -> None:
    """Raise ConflictError if the window overlaps a planned entry on the
    asset, or a planned/running treatment cycle on a treatment unit."""
    clash = store.one(
        "SELECT code, kind FROM schedule_entries WHERE asset_kind = ? AND asset_code = ? "
        "AND status = 'planned' AND starts_at < ? AND ends_at > ? "
        "AND (? IS NULL OR id != ?) ORDER BY starts_at LIMIT 1",
        (asset_kind, asset_code, ends_at, starts_at, exclude_entry_id, exclude_entry_id),
    )
    if clash is not None:
        raise ConflictError(
            f"{asset_kind} {asset_code} already has {clash['kind']} booking "
            f"{clash['code']} overlapping that window"
        )
    if asset_kind == "treatment_unit":
        cycle = store.one(
            "SELECT tc.code FROM treatment_cycles tc "
            "JOIN treatment_units u ON u.id = tc.unit_id WHERE u.code = ? "
            "AND tc.status IN ('planned', 'running') "
            "AND tc.planned_start < ? AND tc.planned_end > ? "
            "AND (? IS NULL OR tc.id != ?) ORDER BY tc.planned_start LIMIT 1",
            (asset_code, ends_at, starts_at, exclude_cycle_id, exclude_cycle_id),
        )
        if cycle is not None:
            raise ConflictError(
                f"treatment unit {asset_code} already has cycle {cycle['code']} "
                "overlapping that window"
            )


def book_entry(
    store: Store,
    actor: str | None,
    code: str,
    kind: str,
    starts_at: str,
    ends_at: str,
    asset_kind: str | None = None,
    asset_code: str | None = None,
    heat_code: str | None = None,
    cycle_code: str | None = None,
    work_order_code: str | None = None,
    title: str = "",
) -> dict[str, Any]:
    """Book one calendar entry. Heat entries take the heat's furnace,
    treatment entries the cycle's unit, pour entries a named ladle, and
    maintenance entries any named asset."""
    code = clean_code(code, "schedule entry code")
    kind = specs.check_member(kind, specs.SCHEDULE_KINDS, "schedule kind")
    starts_at, ends_at = _window(starts_at, ends_at)
    with store.audited(actor, "book", "schedule_entry", code) as entry:
        resolved_kind, resolved_code, heat_id, cycle_id = _resolve_asset(
            store, kind, asset_kind, asset_code, heat_code, cycle_code
        )
        asset = assets.get_asset(store, resolved_kind, resolved_code)
        if asset["status"] == "retired":
            raise ConflictError(f"{resolved_kind} {resolved_code} is retired")
        if kind != "maintenance" and asset["status"] in ("maintenance", "relining"):
            raise ConflictError(f"{resolved_kind} {resolved_code} is {asset['status']}")
        work_order_id = None
        if work_order_code:
            row = store.one_or_raise(
                "SELECT id FROM work_orders WHERE code = ?",
                (clean_code(work_order_code, "work order code"),),
                "work order",
                work_order_code,
            )
            work_order_id = int(row["id"])
        check_conflicts(
            store, resolved_kind, resolved_code, starts_at, ends_at, exclude_cycle_id=cycle_id
        )
        store.insert_unique(
            "INSERT INTO schedule_entries (code, kind, asset_kind, asset_code, heat_id, "
            "cycle_id, work_order_id, title, starts_at, ends_at, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                code,
                kind,
                resolved_kind,
                resolved_code,
                heat_id,
                cycle_id,
                work_order_id,
                title.strip(),
                starts_at,
                ends_at,
                utc_now(),
            ),
            "schedule entry",
            code,
        )
        entry.detail = f"{kind} {resolved_code} {starts_at}"
    return get_entry(store, code)


def _resolve_asset(
    store: Store,
    kind: str,
    asset_kind: str | None,
    asset_code: str | None,
    heat_code: str | None,
    cycle_code: str | None,
) -> tuple[str, str, int | None, int | None]:
    if kind == "heat":
        if not heat_code:
            raise ValidationError("a heat booking needs a heat code")
        heat = heats.get_heat(store, heat_code)
        if heat["status"] not in ("planned", "melted"):
            raise ConflictError(f"heat {heat['code']} is {heat['status']}; cannot schedule")
        return "furnace", str(heat["furnace_code"]), int(heat["id"]), None
    if kind == "treatment":
        if not cycle_code:
            raise ValidationError("a treatment booking needs a cycle code")
        cycle = treatment.get_cycle(store, cycle_code)
        return "treatment_unit", str(cycle["unit_code"]), None, int(cycle["id"])
    if kind == "pour":
        if not asset_code:
            raise ValidationError("a pour booking needs a ladle code")
        heat_id = int(heats.get_heat(store, heat_code)["id"]) if heat_code else None
        return "ladle", clean_code(asset_code, "ladle code"), heat_id, None
    if not asset_kind or not asset_code:
        raise ValidationError("a maintenance window needs an asset kind and code")
    return (
        specs.check_member(asset_kind, specs.ASSET_KINDS, "asset kind"),
        clean_code(asset_code, "asset code"),
        None,
        None,
    )


def get_entry(store: Store, code: str) -> dict[str, Any]:
    cleaned = clean_code(code, "schedule entry code")
    entry = store.one_or_raise(_SELECT + "WHERE e.code = ?", (cleaned,), "schedule entry", cleaned)
    entry["changes"] = store.rows(
        "SELECT old_starts_at, old_ends_at, new_starts_at, new_ends_at, reason, actor, "
        "created_at FROM schedule_changes WHERE entry_id = ? ORDER BY id",
        (entry["id"],),
    )
    entry["planned_minutes"] = (
        int(
            (
                parse_moment(entry["ends_at"], "ends at")
                - parse_moment(entry["starts_at"], "starts at")
            ).total_seconds()
        )
        // 60
    )
    return entry


def list_entries(
    store: Store,
    asset_code: str | None = None,
    kind: str | None = None,
    since: str | None = None,
    until: str | None = None,
) -> list[dict[str, Any]]:
    if since:
        parse_moment(since, "since")
    if until:
        parse_moment(until, "until")
    asset = clean_code(asset_code, "asset code") if asset_code else None
    wanted = specs.check_member(kind, specs.SCHEDULE_KINDS, "schedule kind") if kind else None
    return store.rows(
        _SELECT + "WHERE (? IS NULL OR e.asset_code = ?) AND (? IS NULL OR e.kind = ?) "
        "AND (? IS NULL OR e.ends_at > ?) AND (? IS NULL OR e.starts_at < ?) "
        "ORDER BY e.starts_at, e.code",
        (asset, asset, wanted, wanted, since, since, until, until),
    )


def reschedule_entry(
    store: Store,
    actor: str | None,
    code: str,
    starts_at: str,
    ends_at: str,
    reason: str,
) -> dict[str, Any]:
    """Move a planned entry, keeping the old window and the reason."""
    starts_at, ends_at = _window(starts_at, ends_at)
    reason = clean_text(reason, "reschedule reason")
    with store.audited(actor, "reschedule", "schedule_entry", code) as audit_entry:
        entry = get_entry(store, code)
        audit_entry.code = entry["code"]
        audit_entry.detail = reason
        if entry["status"] != "planned":
            raise ConflictError(f"schedule entry {entry['code']} is {entry['status']}")
        check_conflicts(
            store,
            entry["asset_kind"],
            entry["asset_code"],
            starts_at,
            ends_at,
            exclude_entry_id=int(entry["id"]),
            exclude_cycle_id=entry["cycle_id"],
        )
        store.conn.execute(
            "INSERT INTO schedule_changes (entry_id, old_starts_at, old_ends_at, "
            "new_starts_at, new_ends_at, reason, actor, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                entry["id"],
                entry["starts_at"],
                entry["ends_at"],
                starts_at,
                ends_at,
                reason,
                audit_entry.actor,
                utc_now(),
            ),
        )
        store.conn.execute(
            "UPDATE schedule_entries SET starts_at = ?, ends_at = ? WHERE id = ?",
            (starts_at, ends_at, entry["id"]),
        )
    return get_entry(store, code)


def set_entry_status(store: Store, actor: str | None, code: str, status: str) -> dict[str, Any]:
    wanted = specs.check_member(status, specs.SCHEDULE_STATUSES, "schedule status")
    if wanted == "planned":
        raise ValidationError("a schedule entry cannot return to planned; book a new one")
    with store.audited(actor, wanted, "schedule_entry", code) as audit_entry:
        entry = get_entry(store, code)
        audit_entry.code = entry["code"]
        if entry["status"] != "planned":
            raise ConflictError(f"schedule entry {entry['code']} is already {entry['status']}")
        store.conn.execute(
            "UPDATE schedule_entries SET status = ? WHERE id = ?", (wanted, entry["id"])
        )
    return get_entry(store, code)

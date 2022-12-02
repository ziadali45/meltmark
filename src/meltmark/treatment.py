"""Heat treatment: units (furnaces, ovens, quench tanks) and cycles.

A cycle is scheduled on one unit for one lot with a temperature/time
profile. Overlapping planned or running cycles on the same unit are
refused, and the load may not exceed the unit's capacity."""

from typing import Any

from meltmark import lots, specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store, utc_now
from meltmark.units import (
    clean_code,
    clean_text,
    code_filter,
    parse_moment,
    require_non_negative,
    require_positive,
)

_CYCLE_SELECT = (
    "SELECT c.*, u.code AS unit_code, l.code AS lot_code, o.code AS order_code, "
    "a.code AS alloy_code, a.hardness_min_hb, a.hardness_max_hb "
    "FROM treatment_cycles c JOIN treatment_units u ON u.id = c.unit_id "
    "JOIN lots l ON l.id = c.lot_id JOIN orders o ON o.id = l.order_id "
    "JOIN alloys a ON a.id = o.alloy_id "
)


def create_unit(
    store: Store,
    actor: str | None,
    code: str,
    name: str,
    kind: str,
    max_load_g: int,
) -> dict[str, Any]:
    code = clean_code(code, "treatment unit code")
    name = clean_text(name, "treatment unit name")
    kind = specs.check_member(kind, specs.TREATMENT_UNIT_KINDS, "unit kind")
    require_positive(max_load_g, "maximum load")
    with store.audited(actor, "create", "treatment_unit", code) as entry:
        entry.detail = f"kind={kind}"
        store.insert_unique(
            "INSERT INTO treatment_units (code, name, kind, max_load_g, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (code, name, kind, max_load_g, utc_now()),
            "treatment unit",
            code,
        )
    return get_unit(store, code)


def get_unit(store: Store, code: str) -> dict[str, Any]:
    code = clean_code(code, "treatment unit code")
    return store.one_or_raise(
        "SELECT * FROM treatment_units WHERE code = ?", (code,), "treatment unit", code
    )


def list_units(store: Store, status: str | None = None) -> list[dict[str, Any]]:
    s = specs.check_member(status, specs.TREATMENT_UNIT_STATUSES, "status") if status else None
    return store.rows(
        "SELECT u.*, COUNT(c.id) AS cycles FROM treatment_units u "
        "LEFT JOIN treatment_cycles c ON c.unit_id = u.id "
        "WHERE (? IS NULL OR u.status = ?) GROUP BY u.id ORDER BY u.code",
        (s, s),
    )


def set_unit_status(store: Store, actor: str | None, code: str, status: str) -> dict[str, Any]:
    status = specs.check_member(status, specs.TREATMENT_UNIT_STATUSES, "status")
    with store.audited(actor, "set_status", "treatment_unit", code) as entry:
        unit = get_unit(store, code)
        entry.code = unit["code"]
        entry.detail = f"status={status}"
        if unit["status"] == status:
            raise ConflictError(f"treatment unit {unit['code']} is already {status}")
        if unit["status"] == "retired":
            raise ConflictError(f"treatment unit {unit['code']} is retired")
        running = store.aggregate(
            "SELECT COUNT(*) AS n FROM treatment_cycles WHERE unit_id = ? AND status = 'running'",
            (unit["id"],),
        )
        if running["n"]:
            raise ConflictError(f"treatment unit {unit['code']} has a running cycle")
        store.conn.execute(
            "UPDATE treatment_units SET status = ? WHERE id = ?", (status, unit["id"])
        )
    return get_unit(store, code)


def schedule_cycle(
    store: Store,
    actor: str | None,
    code: str,
    unit_code: str,
    lot_code: str,
    kind: str,
    planned_start: str,
    planned_end: str,
    peak_temp_c: int,
    soak_minutes: int,
    load_g: int,
) -> dict[str, Any]:
    """Schedule a cycle. The window must be forward, the profile plausible,
    the load within unit capacity, and no other planned/running cycle on
    the unit may overlap the window."""
    code = clean_code(code, "cycle code")
    kind = specs.check_member(kind, specs.TREATMENT_KINDS, "treatment kind")
    start = parse_moment(planned_start, "planned start")
    end = parse_moment(planned_end, "planned end")
    if end <= start:
        raise ValidationError("planned end must be after planned start")
    if not (0 < peak_temp_c <= 1400):
        raise ValidationError(f"peak temperature must be 1..1400 C, got {peak_temp_c}")
    require_non_negative(soak_minutes, "soak minutes")
    require_positive(load_g, "load mass")
    with store.audited(actor, "schedule", "treatment_cycle", code) as entry:
        unit = get_unit(store, unit_code)
        if unit["status"] != "available":
            raise ConflictError(f"treatment unit {unit['code']} is {unit['status']}")
        if load_g > unit["max_load_g"]:
            raise ConflictError(
                f"load {load_g} g exceeds unit {unit['code']} capacity {unit['max_load_g']} g"
            )
        lot = lots.get_lot(store, lot_code)
        if lot["status"] == "scrapped":
            raise ConflictError(f"lot {lot['code']} is scrapped; nothing to treat")
        clash = store.one(
            "SELECT code FROM treatment_cycles WHERE unit_id = ? "
            "AND status IN ('planned', 'running') "
            "AND planned_start < ? AND planned_end > ? ORDER BY planned_start LIMIT 1",
            (unit["id"], planned_end, planned_start),
        )
        if clash is not None:
            raise ConflictError(
                f"unit {unit['code']} already has cycle {clash['code']} overlapping that window"
            )
        window = store.one(
            "SELECT code FROM schedule_entries WHERE asset_kind = 'treatment_unit' "
            "AND asset_code = ? AND status = 'planned' AND kind = 'maintenance' "
            "AND starts_at < ? AND ends_at > ? ORDER BY starts_at LIMIT 1",
            (unit["code"], planned_end, planned_start),
        )
        if window is not None:
            raise ConflictError(
                f"unit {unit['code']} is under maintenance window {window['code']} then"
            )
        store.insert_unique(
            "INSERT INTO treatment_cycles (code, unit_id, lot_id, kind, planned_start, "
            "planned_end, peak_temp_c, soak_minutes, load_g, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                code,
                unit["id"],
                lot["id"],
                kind,
                planned_start,
                planned_end,
                peak_temp_c,
                soak_minutes,
                load_g,
                utc_now(),
            ),
            "treatment cycle",
            code,
        )
        entry.detail = f"{kind} lot={lot['code']}"
    return get_cycle(store, code)


def get_cycle(store: Store, code: str) -> dict[str, Any]:
    code = clean_code(code, "cycle code")
    row = store.one_or_raise(_CYCLE_SELECT + "WHERE c.code = ?", (code,), "treatment cycle", code)
    row["planned_minutes"] = (
        int(
            (
                parse_moment(row["planned_end"], "planned end")
                - parse_moment(row["planned_start"], "planned start")
            ).total_seconds()
        )
        // 60
    )
    return row


def list_cycles(
    store: Store, status: str | None = None, unit_code: str | None = None
) -> list[dict[str, Any]]:
    return store.filtered(
        _CYCLE_SELECT,
        [
            specs.member_filter("c.status = ?", status, specs.CYCLE_STATUSES, "status"),
            code_filter("u.code = ?", unit_code, "treatment unit code"),
        ],
        "c.planned_start, c.code",
    )

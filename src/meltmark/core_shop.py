"""Core shop: machines, sand/binder recipes, production batches, defects,
core inventory by part, and core-to-mold assembly checks.

Production records good and scrap cores as exact counts; inventory is
derived (good production minus issues to molds), never a stored balance
that can drift from the records behind it.
"""

from typing import Any

from meltmark import specs
from meltmark.errors import ConflictError
from meltmark.store import Store, utc_now
from meltmark.units import clean_code, clean_text, require_non_negative


def create_machine(
    store: Store,
    actor: str | None,
    code: str,
    name: str,
    kind: str,
    capacity_per_hour: int = 0,
) -> dict[str, Any]:
    code = clean_code(code, "core machine code")
    name = clean_text(name, "core machine name")
    kind = specs.check_member(kind, specs.CORE_MACHINE_KINDS, "core machine kind")
    require_non_negative(capacity_per_hour, "capacity per hour")
    with store.audited(actor, "create", "core_machine", code) as entry:
        entry.detail = f"kind={kind}"
        store.insert_unique(
            "INSERT INTO core_machines (code, name, kind, capacity_per_hour, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (code, name, kind, capacity_per_hour, utc_now()),
            "core machine",
            code,
        )
    return get_machine(store, code)


def get_machine(store: Store, code: str) -> dict[str, Any]:
    cleaned = clean_code(code, "core machine code")
    return store.one_or_raise(
        "SELECT m.*, COUNT(p.id) AS production_batches, "
        "COALESCE(SUM(p.quantity_good), 0) AS cores_made "
        "FROM core_machines m LEFT JOIN core_production p ON p.machine_id = m.id "
        "WHERE m.code = ? GROUP BY m.id",
        (cleaned,),
        "core machine",
        cleaned,
    )


def list_machines(store: Store, status: str | None = None) -> list[dict[str, Any]]:
    wanted = (
        specs.check_member(status, specs.CORE_MACHINE_STATUSES, "machine status")
        if status
        else None
    )
    return store.rows(
        "SELECT m.*, COUNT(p.id) AS production_batches "
        "FROM core_machines m LEFT JOIN core_production p ON p.machine_id = m.id "
        "WHERE (? IS NULL OR m.status = ?) GROUP BY m.id ORDER BY m.code",
        (wanted, wanted),
    )


def set_machine_status(store: Store, actor: str | None, code: str, status: str) -> dict[str, Any]:
    status = specs.check_member(status, specs.CORE_MACHINE_STATUSES, "machine status")
    with store.audited(actor, "set_status", "core_machine", code) as entry:
        machine = get_machine(store, code)
        entry.code = machine["code"]
        entry.detail = f"status={status}"
        if machine["status"] == status:
            raise ConflictError(f"core machine {machine['code']} is already {status}")
        if machine["status"] == "retired":
            raise ConflictError(f"core machine {machine['code']} is retired")
        store.conn.execute(
            "UPDATE core_machines SET status = ? WHERE id = ?", (status, machine["id"])
        )
    return get_machine(store, code)

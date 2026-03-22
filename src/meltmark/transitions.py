"""Shared status transitions for catalogue entities.

Many entities share one shape: validate the wanted status, fetch the
row inside an audited transaction, refuse a no-op or a move out of a
final status, update, and return the fresh row. Domain modules keep
their own vocabulary and extra guards; this owns the repeated spine.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from meltmark import specs
from meltmark.errors import ConflictError
from meltmark.store import Store, require_identifier

# One catalogue status setter: (store, actor, code, status) -> fresh row.
StatusSetter = Callable[[Store, str | None, str, str], dict[str, Any]]


def change_status(
    store: Store,
    actor: str | None,
    entity: str,
    code: str,
    table: str,
    label: str,
    getter: Callable[[Store, str], dict[str, Any]],
    status: str,
    final: tuple[str, ...] = (),
    final_suffix: str = "",
    detail: str | None = None,
    action: str = "set_status",
    allow_noop: bool = False,
    detail_arrow: bool = False,
) -> dict[str, Any]:
    """Move one row to ``status`` under audit, refusing no-ops/finals.

    Plant-equipment setters allow re-stating the current status and
    audit the move as ``status old -> new``; catalogue setters refuse
    no-ops. A final status refuses only moves away from it."""
    with store.audited(actor, action, entity, code) as entry:
        row = getter(store, code)
        entry.code = row["code"]
        if detail is not None:
            entry.detail = detail
        elif detail_arrow:
            entry.detail = f"status {row['status']} -> {status}"
        else:
            entry.detail = f"status={status}"
        if row["status"] == status and not allow_noop:
            raise ConflictError(f"{label} {row['code']} is already {status}")
        if row["status"] in final and status != row["status"]:
            raise ConflictError(f"{label} {row['code']} is {row['status']}{final_suffix}")
        safe_table = require_identifier(table, "table")
        store.conn.execute(f"UPDATE {safe_table} SET status = ? WHERE id = ?", (status, row["id"]))
    return getter(store, code)


def status_setter(
    entity: str,
    table: str,
    label: str,
    getter: Callable[[Store, str], dict[str, Any]],
    statuses: tuple[str, ...],
    *,
    final: tuple[str, ...] = (),
    status_label: str = "status",
    detail_is_status: bool = False,
    action: str = "set_status",
    allow_noop: bool = False,
    detail_arrow: bool = False,
    final_suffix: str = "",
) -> StatusSetter:
    """Declare one entity's status setter instead of re-writing the
    validate-then-change spine in every catalogue module. Entities
    with extra guards keep their own function and call change_status
    directly."""

    def setter(store: Store, actor: str | None, code: str, status: str) -> dict[str, Any]:
        wanted = specs.check_member(status, statuses, status_label)
        return change_status(
            store, actor, entity, code, table, label, getter, wanted,
            final=final, detail=wanted if detail_is_status else None,
            action=action, allow_noop=allow_noop,
            detail_arrow=detail_arrow, final_suffix=final_suffix,
        )  # fmt: skip

    return setter

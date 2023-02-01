"""Shared status transitions for catalogue entities.

Many entities share one shape: validate the wanted status, fetch the
row inside an audited transaction, refuse a no-op or a move out of a
final status, update, and return the fresh row. Domain modules keep
their own vocabulary and extra guards; this owns the repeated spine.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from meltmark.errors import ConflictError
from meltmark.store import Store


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
) -> dict[str, Any]:
    """Move one row to ``status`` under audit, refusing no-ops/finals."""
    with store.audited(actor, action, entity, code) as entry:
        row = getter(store, code)
        entry.code = row["code"]
        entry.detail = detail if detail is not None else f"status={status}"
        if row["status"] == status:
            raise ConflictError(f"{label} {row['code']} is already {status}")
        if row["status"] in final:
            raise ConflictError(f"{label} {row['code']} is {row['status']}{final_suffix}")
        store.conn.execute(f"UPDATE {table} SET status = ? WHERE id = ?", (status, row["id"]))
    return getter(store, code)

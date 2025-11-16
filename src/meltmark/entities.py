"""Shared entity access spines for coded register modules.

Dozens of plant registers share one shape: fetch one row by
business code, list rows filtered by status, and decorate each
row with derived state from its child records. The shape lives
here once; each module states its table, its vocabulary and
its decoration, and keeps every rule that is actually its own.
Table names are internal constants, enforced as plain
identifiers by the store before interpolation."""

import re
from collections.abc import Callable
from typing import Any

from meltmark import specs
from meltmark.errors import StoreError
from meltmark.store import Rows, Store

_TABLE = re.compile(r"^[a-z_][a-z0-9_]*$")


def _table(name: str) -> str:
    if not _TABLE.match(name):
        raise StoreError(f"unsafe table identifier: {name!r}")
    return name


Decorate = Callable[[Store, Rows], Rows]
Getter = Callable[[Store, str], dict[str, Any]]
Lister = Callable[..., Rows]


def code_getter(
    table: str,
    what: str,
    decorate: Decorate,
    code_label: str | None = None,
) -> Getter:
    """A getter for one coded register: clean the code, fetch
    the row or raise the typed not-found, decorate it."""

    safe = _table(table)

    def get(store: Store, code: str) -> dict[str, Any]:
        row = store.by_code(f"SELECT * FROM {safe} WHERE code = ?", code, what, code_label)
        return decorate(store, [row])[0]

    get.__doc__ = f"One {what} by code, with its derived state."
    return get


def status_lister(
    table: str,
    statuses: tuple[str, ...],
    decorate: Decorate,
    order_by: str = "name, code",
) -> Lister:
    """A lister for one coded register, optionally filtered to
    one status from its closed vocabulary."""

    safe = _table(table)

    def list_rows(store: Store, status: str | None = None) -> Rows:
        rows = store.filtered(
            f"SELECT * FROM {safe}",
            [specs.member_filter("status = ?", status, statuses, "status")],
            order_by,
        )
        return decorate(store, rows)

    list_rows.__doc__ = f"Rows from {table}, optionally one status only."
    return list_rows


def summarise_children(
    row: dict[str, Any],
    key: str,
    *,
    count_as: str,
    latest_fields: dict[str, str] | None = None,
    sum_fields: dict[str, str] | None = None,
    last_on: tuple[str, str] | None = None,
) -> None:
    """Derived child state on one decorated row: how many
    children, fields copied from the latest child, sums over
    child amounts, and the last child's date. Field names are
    the module's own; the arithmetic is shared."""
    children = row[key]
    latest = children[-1] if children else None
    row[count_as] = len(children)
    for derived, field in (latest_fields or {}).items():
        row[derived] = latest[field] if latest else None
    for derived, field in (sum_fields or {}).items():
        row[derived] = sum(int(child[field]) for child in children)
    if last_on is not None:
        derived, field = last_on
        row[derived] = children[-1][field] if children else None

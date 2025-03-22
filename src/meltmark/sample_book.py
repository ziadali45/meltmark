"""Shared spine for laboratory sample books: a sample row joined
to its heat, decorated with its recorded children, listed newest
first under heat and status filters.

Microstructure and thermal-analysis samples differ in what they
record and how they are judged, but fetching and listing them is
identical mechanics. Table and column names are the domain
module's internal constants, stated once in its SampleBook."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from meltmark import specs
from meltmark.store import Rows, Store


@dataclass(frozen=True)
class SampleBook:
    """One sample table: its label, date column, status vocabulary
    and decorator, stated once by the domain module."""

    table: str
    label: str
    date_column: str
    statuses: tuple[str, ...]
    decorate: Callable[[Store, Rows], Rows]

    @property
    def _select(self) -> str:
        return (
            f"SELECT s.*, h.code AS heat_code FROM {self.table} s "
            "LEFT JOIN heats h ON h.id = s.heat_id"
        )

    def get(self, store: Store, code: str) -> dict[str, Any]:
        row = store.by_code(self._select + " WHERE s.code = ?", code, self.label, "sample code")
        return self.decorate(store, [row])[0]

    def list(self, store: Store, heat_code: str | None = None, status: str | None = None) -> Rows:
        rows = store.filtered(
            self._select,
            [
                ("h.code = ?", heat_code.strip() if heat_code else None),
                specs.member_filter("s.status = ?", status, self.statuses, "status"),
            ],
            f"s.{self.date_column} DESC, s.code",
        )
        return self.decorate(store, rows)

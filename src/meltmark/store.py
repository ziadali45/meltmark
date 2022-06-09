"""SQLite persistence: append-only migrations, one transaction boundary,
audit trail. Values are always bound parameters; IN-lists go through
json_each so no SQL text is ever assembled from values."""

import json
import os
import sqlite3
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from meltmark.errors import StoreError

# Append-only: never edit a shipped migration, add the next number.
MIGRATIONS: tuple[tuple[int, str], ...] = (
    (
        1,
        """
        CREATE TABLE alloys (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL,
            family TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'active',
            melt_temp_c INTEGER,
            pour_temp_c INTEGER,
            created_at TEXT NOT NULL
        );
        CREATE TABLE chemistry (
            alloy_id INTEGER NOT NULL REFERENCES alloys(id),
            element TEXT NOT NULL,
            min_bp INTEGER NOT NULL,
            max_bp INTEGER NOT NULL,
            target_bp INTEGER,
            PRIMARY KEY (alloy_id, element)
        );
        CREATE TABLE customers (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL,
            contact TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL
        );
        CREATE TABLE tooling (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            kind TEXT NOT NULL,
            name TEXT NOT NULL,
            alloy_id INTEGER REFERENCES alloys(id),
            cavities INTEGER NOT NULL DEFAULT 1,
            material TEXT NOT NULL DEFAULT 'other',
            status TEXT NOT NULL DEFAULT 'available',
            created_at TEXT NOT NULL
        );
        CREATE TABLE furnaces (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL,
            kind TEXT NOT NULL,
            capacity_g INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'available',
            lining_heats INTEGER NOT NULL DEFAULT 0,
            lining_limit INTEGER,
            created_at TEXT NOT NULL
        );
        CREATE TABLE orders (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            customer_id INTEGER NOT NULL REFERENCES customers(id),
            alloy_id INTEGER NOT NULL REFERENCES alloys(id),
            tooling_id INTEGER REFERENCES tooling(id),
            part_number TEXT NOT NULL,
            revision TEXT NOT NULL DEFAULT 'A',
            quantity INTEGER NOT NULL,
            casting_weight_g INTEGER NOT NULL,
            unit_price_cents INTEGER NOT NULL,
            due_date TEXT,
            status TEXT NOT NULL DEFAULT 'draft',
            created_at TEXT NOT NULL
        );
        CREATE TABLE heats (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            furnace_id INTEGER NOT NULL REFERENCES furnaces(id),
            alloy_id INTEGER NOT NULL REFERENCES alloys(id),
            status TEXT NOT NULL DEFAULT 'planned',
            poured_g INTEGER,
            good_g INTEGER,
            returns_g INTEGER,
            created_at TEXT NOT NULL
        );
        CREATE TABLE charge_lines (
            id INTEGER PRIMARY KEY,
            heat_id INTEGER NOT NULL REFERENCES heats(id),
            kind TEXT NOT NULL,
            description TEXT NOT NULL,
            mass_g INTEGER NOT NULL,
            cost_cents_per_kg INTEGER NOT NULL DEFAULT 0
        );
        CREATE TABLE audit (
            id INTEGER PRIMARY KEY,
            actor TEXT NOT NULL,
            action TEXT NOT NULL,
            entity TEXT NOT NULL,
            entity_code TEXT NOT NULL,
            detail TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL
        );
        """,
    ),
)


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Store:
    def __init__(self, path: Path) -> None:
        self.path = path
        self._depth = 0
        try:
            existed = path.exists()
            if path.parent != Path(""):
                path.parent.mkdir(parents=True, exist_ok=True)
            self.conn = sqlite3.connect(path)
            self.conn.row_factory = sqlite3.Row
            self.conn.execute("PRAGMA foreign_keys = ON")
            if not existed:
                os.chmod(path, 0o600)
            self._migrate()
        except sqlite3.Error as exc:
            raise StoreError(f"cannot open database {path}: {exc}") from exc

    def close(self) -> None:
        self.conn.close()

    def _migrate(self) -> None:
        numbers = [n for n, _ in MIGRATIONS]
        if numbers != list(range(1, len(numbers) + 1)):
            raise StoreError(f"migrations are not contiguous from 1: {numbers}")
        self.conn.execute(
            "CREATE TABLE IF NOT EXISTS schema_migrations "
            "(version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL)"
        )
        applied = {row[0] for row in self.conn.execute("SELECT version FROM schema_migrations")}
        unknown = applied - set(numbers)
        if unknown:
            raise StoreError(f"database has unknown migrations {sorted(unknown)}; refusing")
        for version, sql in MIGRATIONS:
            if version in applied:
                continue
            # One transaction per migration: schema and its record land together.
            self.conn.execute("BEGIN IMMEDIATE")
            try:
                self.conn.executescript(sql)
                self.conn.execute(
                    "INSERT INTO schema_migrations VALUES (?, ?)", (version, utc_now())
                )
                self.conn.execute("COMMIT")
            except sqlite3.Error as exc:
                self.conn.execute("ROLLBACK")
                raise StoreError(f"migration {version} failed: {exc}") from exc

    @contextmanager
    def transaction(self) -> Iterator[None]:
        """The one transaction boundary. Nested calls join the outer transaction,
        so check-then-write rules re-read inside the same BEGIN IMMEDIATE lock."""
        if self._depth > 0:
            self._depth += 1
            try:
                yield
            finally:
                self._depth -= 1
            return
        self.conn.execute("BEGIN IMMEDIATE")
        self._depth = 1
        try:
            yield
        except BaseException:
            self.conn.execute("ROLLBACK")
            raise
        else:
            self.conn.execute("COMMIT")
        finally:
            self._depth = 0

    @contextmanager
    def savepoint(self, name: str) -> Iterator[None]:
        # Savepoint names are internal constants, never user input.
        self.conn.execute(f"SAVEPOINT {name}")
        try:
            yield
        except BaseException:
            self.conn.execute(f"ROLLBACK TO {name}")
            self.conn.execute(f"RELEASE {name}")
            raise
        else:
            self.conn.execute(f"RELEASE {name}")

    def audit(self, actor: str, action: str, entity: str, code: str, detail: str = "") -> None:
        self.conn.execute(
            "INSERT INTO audit (actor, action, entity, entity_code, detail, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (actor, action, entity, code, detail, utc_now()),
        )

    def rows(self, sql: str, params: Sequence[Any] = ()) -> list[dict[str, Any]]:
        return [dict(r) for r in self.conn.execute(sql, params)]

    def one(self, sql: str, params: Sequence[Any] = ()) -> dict[str, Any] | None:
        row = self.conn.execute(sql, params).fetchone()
        return dict(row) if row is not None else None

    def in_rows(self, table_sql: str, values: Sequence[Any]) -> list[dict[str, Any]]:
        """Fetch rows whose code is in ``values`` with one bound JSON parameter."""
        return self.rows(table_sql, (json.dumps(list(values)),))

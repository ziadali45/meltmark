"""SQLite persistence: one transaction boundary and the audit trail.
Schema lives in migrations.py. Values are always bound parameters;
IN-lists go through json_each so no SQL text is assembled from values."""

import json
import os
import re
import sqlite3
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from meltmark.errors import ConflictError, NotFoundError, StoreError
from meltmark.migrations import MIGRATIONS
from meltmark.units import clean_actor, clean_code

Row = dict[str, Any]
Rows = list[Row]

_IDENTIFIER = re.compile(r"^[a-z_][a-z0-9_]*(\.[a-z_][a-z0-9_]*)?$")
_ORDER_TERM = r"[a-z_][a-z0-9_]*(\.[a-z_][a-z0-9_]*)?( IS (NOT )?NULL)?( DESC| ASC)?"
_ORDERING = re.compile(rf"^{_ORDER_TERM}(, {_ORDER_TERM})*$")


def require_identifier(value: str, label: str) -> str:
    """Refuse any interpolated SQL name that is not a plain
    internal identifier, so caller constants are enforced, not
    merely trusted. Shared by every module that must
    interpolate a table or column name."""
    if not _IDENTIFIER.match(value):
        raise StoreError(f"unsafe {label} identifier: {value!r}")
    return value


def _require_ordering(value: str) -> str:
    if not _ORDERING.match(value):
        raise StoreError(f"unsafe ordering identifier: {value!r}")
    return value


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class AuditEntry:
    """One mutation's audit record, filled in while the mutation runs and
    written by Store.audited when the block succeeds. The code may be
    refined to the canonical business code once the row is re-read."""

    def __init__(self, actor: str, action: str, entity: str, code: str) -> None:
        self.actor = actor
        self.action = action
        self.entity = entity
        self.code = code
        self.detail = ""

    def canonical(self, row: Row) -> None:
        """Refine the audited code to the row's canonical business
        code, so a lookup by a variant spelling still audits the
        code as stored."""
        self.code = str(row["code"])


class Store:
    def __init__(self, path: Path) -> None:
        self.path = path
        self._depth = 0
        # Mode the file carried before this open tightened it,
        # so the health check can still report loose permissions
        # it found rather than the 0600 applied below.
        self.mode_before_open = path.stat().st_mode & 0o777 if path.exists() else None
        try:
            if path.parent != Path(""):
                path.parent.mkdir(parents=True, exist_ok=True)
            self.conn = sqlite3.connect(path)
            self.conn.row_factory = sqlite3.Row
            self.conn.execute("PRAGMA foreign_keys = ON")
            # Two CLI invocations at once should queue briefly
            # instead of surfacing a raw locking error.
            self.conn.execute("PRAGMA busy_timeout = 5000")
            # The database holds the whole foundry record; keep it
            # owner-only whether this open created it or found it.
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
            # One transaction per migration: schema and its record land
            # together. executescript implicitly commits any open
            # transaction first, so the BEGIN rides inside the script
            # itself and the record insert joins that transaction.
            try:
                self.conn.executescript("BEGIN IMMEDIATE;\n" + sql)
                self.conn.execute(
                    "INSERT INTO schema_migrations VALUES (?, ?)", (version, utc_now())
                )
                self.conn.execute("COMMIT")
            except sqlite3.Error as exc:
                if self.conn.in_transaction:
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
    def mutation(self, actor: str | None) -> Iterator[str]:
        """The boundary every mutation crosses: a required non-blank actor,
        cleaned once, inside the one transaction. Yields the actor to audit."""
        who = clean_actor(actor)
        with self.transaction():
            yield who

    @contextmanager
    def audited(
        self, actor: str | None, action: str, entity: str, code: str
    ) -> Iterator[AuditEntry]:
        """A mutation that audits itself: the actor is required and cleaned,
        the block runs in the one transaction, and the audit row lands in
        the same transaction only when the block succeeds."""
        entry = AuditEntry(clean_actor(actor), action, entity, clean_code(code))
        with self.transaction():
            yield entry
            self.audit(entry.actor, entry.action, entry.entity, entry.code, entry.detail)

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

    def insert_unique(self, sql: str, params: Sequence[Any], what: str, code: str) -> int:
        """Insert a row whose business code is unique, translating the
        integrity failure into the typed conflict every creator reports.
        Returns the new row id."""
        try:
            cursor = self.conn.execute(sql, params)
        except sqlite3.IntegrityError as exc:
            raise ConflictError(f"{what} code already exists: {code}") from exc
        return int(cursor.lastrowid or 0)

    def insert_audited(
        self,
        actor: str | None,
        entity: str,
        code: str,
        detail: str,
        table: str,
        values: dict[str, Any],
        what: str,
    ) -> int:
        """Create one coded row under audit: the actor and timestamp are
        stamped here, column names are the caller's internal constants,
        and values stay bound parameters. Returns the new row id."""
        with self.audited(actor, "create", entity, code) as entry:
            entry.detail = detail
            return self.insert_audited_row(entry, table, values, what, code)

    def insert_audited_row(
        self,
        entry: AuditEntry,
        table: str,
        values: dict[str, Any],
        what: str,
        code: str,
    ) -> int:
        """Insert one coded row inside an audited block the caller
        already opened, stamping actor and timestamp from the entry.
        Table and column names are enforced plain identifiers."""
        stamped = {**values, "actor": entry.actor, "created_at": utc_now()}
        require_identifier(table, "table")
        columns = ", ".join(require_identifier(name, "column") for name in stamped)
        marks = ", ".join("?" for _ in stamped)
        return self.insert_unique(
            f"INSERT INTO {table} ({columns}) VALUES ({marks})",
            tuple(stamped.values()),
            what,
            code,
        )

    def audit(self, actor: str, action: str, entity: str, code: str, detail: str = "") -> None:
        # Join the caller's transaction when there is one; standalone audit
        # writes still commit atomically instead of leaking an implicit
        # sqlite transaction that would block the next BEGIN IMMEDIATE.
        with self.transaction():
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

    def aggregate(self, sql: str, params: Sequence[Any] = ()) -> dict[str, Any]:
        """Fetch an aggregate row (COUNT/SUM without GROUP BY), which SQLite
        always returns. A missing row means the store is broken, so it is a
        typed store error rather than an assert callers must narrow."""
        row = self.one(sql, params)
        if row is None:
            raise StoreError("aggregate query returned no row")
        return row

    def one_or_raise(self, sql: str, params: Sequence[Any], what: str, code: str) -> dict[str, Any]:
        """Fetch one row by business code or raise the typed not-found error
        every getter reports."""
        row = self.one(sql, params)
        if row is None:
            raise NotFoundError(f"{what} not found: {code}")
        return row

    def by_code(
        self, sql: str, code: str, what: str, code_label: str | None = None
    ) -> dict[str, Any]:
        """Clean a business code and fetch its row or raise not-found.

        The code label for validation defaults to the entity label plus
        "code", matching the wording getters used before this was shared.
        """
        cleaned = clean_code(code, code_label or f"{what} code")
        return self.one_or_raise(sql, (cleaned,), what, cleaned)

    def filtered(
        self,
        sql: str,
        filters: Sequence[tuple[str, Any]],
        order_by: str,
        group_by: str | None = None,
    ) -> list[dict[str, Any]]:
        """Run ``sql`` with the given ``(clause, value)`` filters, skipping
        values that are None, so list queries share one WHERE builder.
        Clauses are fixed strings from the caller; values stay bound."""
        active = [(clause, value) for clause, value in filters if value is not None]
        where = f" WHERE {' AND '.join(clause for clause, _ in active)}" if active else ""
        grouping = f" GROUP BY {_require_ordering(group_by)}" if group_by else ""
        ordering = _require_ordering(order_by)
        return self.rows(sql + where + grouping + f" ORDER BY {ordering}", [v for _, v in active])

    def decorated_filtered(
        self,
        sql: str,
        filters: Sequence[tuple[str, Any]],
        order_by: str,
        decorate: Callable[[dict[str, Any]], dict[str, Any]],
    ) -> list[dict[str, Any]]:
        """filtered() with each row decorated by the caller's derived
        fields, so listing modules state only their decoration."""
        return [decorate(row) for row in self.filtered(sql, filters, order_by)]

    def in_rows(self, table_sql: str, values: Sequence[Any]) -> list[dict[str, Any]]:
        """Fetch rows whose code is in ``values`` with one bound JSON parameter."""
        return self.rows(table_sql, (json.dumps(list(values)),))

    def resolve_code(self, table: str, code: str, what: str) -> int:
        """Row id for a business code in an internal table, or the typed
        not-found error every reference lookup reports."""
        safe_table = require_identifier(table, "table")
        found = self.one(f"SELECT id FROM {safe_table} WHERE code = ?", (code.strip(),))
        if found is None:
            raise NotFoundError(f"{what} not found: {code}")
        return int(found["id"])

    def attach_children(
        self,
        rows: list[dict[str, Any]],
        table: str,
        foreign_key: str,
        key: str,
        order_by: str,
    ) -> list[dict[str, Any]]:
        """Attach child rows to parent rows under ``key`` with one batched
        fetch for the whole list, replacing a getter call per parent.
        Table, key and ordering are internal constants from the caller;
        parent ids stay bound through one JSON parameter."""
        for row in rows:
            row[key] = []
        if not rows:
            return rows
        safe_table = require_identifier(table, "table")
        safe_key = require_identifier(foreign_key, "foreign key")
        ordering = _require_ordering(order_by)
        children = self.in_rows(
            f"SELECT * FROM {safe_table} WHERE {safe_key} IN "
            f"(SELECT value FROM json_each(?)) ORDER BY {ordering}",
            [row["id"] for row in rows],
        )
        by_parent = {int(row["id"]): row for row in rows}
        for child in children:
            parent = by_parent.get(int(child[foreign_key]))
            if parent is not None:
                parent[key].append(child)
        return rows

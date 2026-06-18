import hashlib
import os
import stat
from pathlib import Path

import pytest

from meltmark.migrations import MIGRATIONS
from meltmark.store import Store


def test_db_created_0600_and_migrated(tmp_path: Path) -> None:
    path = tmp_path / "a.db"
    store = Store(path)
    assert stat.S_IMODE(os.stat(path).st_mode) == 0o600
    tables = {r["name"] for r in store.rows("SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"alloys", "orders", "heats", "audit", "schema_migrations"} <= tables
    store.close()
    # Reopening applies nothing twice and keeps data.
    store = Store(path)
    versions = [r["version"] for r in store.rows("SELECT version FROM schema_migrations")]
    assert versions == [number for number, _ in MIGRATIONS]
    indexes = {
        r["name"]
        for r in store.rows(
            "SELECT name FROM sqlite_master WHERE type='index' AND name LIKE 'idx_%'"
        )
    }
    assert len(indexes) >= 60
    assert {"idx_heats_furnace", "idx_audit_entity", "idx_invoices_customer"} <= indexes
    store.close()


def test_migration_sql_is_append_only_pinned() -> None:
    # Shared column fragments may be renamed or regrouped, but the
    # SQL every shipped migration runs must never change. Adding a
    # migration updates this pin deliberately, in the same commit.
    digest = hashlib.sha256(repr(MIGRATIONS).encode()).hexdigest()
    assert digest == "c3774e6199b8fced2fd20816cbca081df78eac8497f9e0f69f50a62277f621db"
    assert [number for number, _ in MIGRATIONS] == list(range(1, 141))


def test_existing_db_tightened_to_0600(tmp_path: Path) -> None:
    path = tmp_path / "loose.db"
    Store(path).close()
    os.chmod(path, 0o644)
    Store(path).close()
    assert stat.S_IMODE(os.stat(path).st_mode) == 0o600


def test_failed_migration_rolls_back_whole_script(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from meltmark import store as store_module
    from meltmark.errors import StoreError

    path = tmp_path / "bad.db"
    bad = [(1, "CREATE TABLE partial (x INTEGER); INSERT INTO missing VALUES (1);")]
    monkeypatch.setattr(store_module, "MIGRATIONS", bad)
    with pytest.raises(StoreError, match="migration 1 failed"):
        Store(path)
    monkeypatch.undo()
    reopened = Store(path)
    tables = {r["name"] for r in reopened.rows("SELECT name FROM sqlite_master WHERE type='table'")}
    assert "partial" not in tables
    reopened.close()


def test_transaction_rolls_back_on_failure(store: Store) -> None:
    with pytest.raises(RuntimeError), store.transaction():
        store.audit("sam", "create", "alloy", "X1")
        raise RuntimeError("injected failure")
    assert store.rows("SELECT * FROM audit") == []


def test_nested_transaction_joins_outer(store: Store) -> None:
    with pytest.raises(RuntimeError), store.transaction():
        with store.transaction():
            store.audit("sam", "create", "alloy", "X1")
        raise RuntimeError("outer fails after inner succeeded")
    assert store.rows("SELECT * FROM audit") == []


def test_savepoint_rolls_back_one_row(store: Store) -> None:
    with store.transaction():
        store.audit("sam", "create", "alloy", "KEEP")
        with pytest.raises(RuntimeError), store.savepoint("row1"):
            store.audit("sam", "create", "alloy", "DROP")
            raise RuntimeError("bad row")
    codes = [r["entity_code"] for r in store.rows("SELECT entity_code FROM audit ORDER BY id")]
    assert codes == ["KEEP"]


def test_aggregate_always_returns_a_row(store: Store) -> None:
    assert store.aggregate("SELECT COUNT(*) AS n FROM alloys") == {"n": 0}


def test_audited_writes_audit_only_on_success(store: Store) -> None:
    with store.audited(" sam ", "create", "alloy", "raw-code") as entry:
        entry.code, entry.detail = "GJL250", "family=iron"
    rows = store.rows("SELECT actor, action, entity_code, detail FROM audit")
    assert rows == [
        {"actor": "sam", "action": "create", "entity_code": "GJL250", "detail": "family=iron"}
    ]
    with pytest.raises(RuntimeError), store.audited("sam", "create", "alloy", "X2"):
        raise RuntimeError("mutation fails")
    assert store.aggregate("SELECT COUNT(*) AS n FROM audit") == {"n": 1}


def test_filtered_orders_nulls_last_and_refuses_unsafe_terms(store: Store) -> None:
    from meltmark.errors import StoreError

    store.conn.execute(
        "INSERT INTO customers (code, name, contact, created_at) "
        "VALUES ('C1', 'One', '', '2026-01-01'), ('C2', 'Two', '', '2026-01-01')"
    )
    rows = store.filtered("SELECT code FROM customers", [], "contact IS NULL, code")
    assert [row["code"] for row in rows] == ["C1", "C2"]
    with pytest.raises(StoreError, match="unsafe ordering"):
        store.filtered("SELECT code FROM customers", [], "code; DROP TABLE customers")


def test_attach_children_batches_and_keeps_empty_parents(store: Store) -> None:
    assert store.attach_children([], "audit", "id", "entries", "id") == []
    for code in ("A1", "A2"):
        store.audit("sam", "create", "alloy", code)
    parents = [{"id": 1}, {"id": 2}, {"id": 99}]
    attached = store.attach_children(parents, "audit", "id", "entries", "entity_code")
    assert [entry["entity_code"] for entry in attached[0]["entries"]] == ["A1"]
    assert [entry["entity_code"] for entry in attached[1]["entries"]] == ["A2"]
    assert attached[2]["entries"] == []

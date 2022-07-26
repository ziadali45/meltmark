import os
from pathlib import Path

import pytest

from cliutil import run, run_json
from meltmark.migrations import MIGRATIONS
from meltmark.store import Store
from seed import seed_lot


def test_health_healthy(db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    store = Store(db)
    seed_lot(store)
    store.close()
    code, payload = run_json(db, capsys, "health")
    assert code == 0
    assert payload["status"] == "healthy"
    assert payload["schema_version"] == MIGRATIONS[-1][0]
    assert payload["integrity"] == "ok"
    assert payload["foreign_key_violations"] == 0
    assert payload["counts"]["lots"] == 1
    assert payload["file_mode"] == "0600"
    assert payload["problems"] == []


def test_health_degraded_on_loose_permissions(db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert run(db, "init") == 0
    capsys.readouterr()
    os.chmod(db, 0o644)
    code, payload = run_json(db, capsys, "health")
    assert code == 0  # degraded is reported, not a healthcheck failure
    assert payload["status"] == "degraded"
    assert payload["warnings"]


def test_health_unhealthy_on_foreign_key_violation(
    db: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    store = Store(db)
    seed_lot(store)
    store.conn.execute("PRAGMA foreign_keys = OFF")
    with store.transaction():
        store.conn.execute("DELETE FROM molds WHERE code = 'M-1'")
    store.close()
    code, payload = run_json(db, capsys, "health")
    assert code == 1
    assert payload["status"] == "unhealthy"
    assert payload["foreign_key_violations"] >= 1

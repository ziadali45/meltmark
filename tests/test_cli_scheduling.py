from pathlib import Path

import pytest

from cliutil import actor_json, run_json
from meltmark.store import Store
from seed import seed_foundry

Capsys = pytest.CaptureFixture[str]


def test_schedule_commands(tmp_path: Path, capsys: Capsys) -> None:
    db = tmp_path / "cli.db"
    store = Store(db)
    seed_foundry(store)
    store.close()
    book = ("schedule", "book", "--code", "SCH-1", "--kind", "heat", "--heat", "H-1")
    book += ("--starts-at", "2026-12-27T08:00:00+00:00", "--ends-at", "2026-12-27T12:00:00+00:00")
    code, entry = actor_json(db, capsys, "sam", *book)
    assert code == 0
    assert entry["asset_code"] == "F1"
    clash = ("schedule", "book", "--code", "SCH-2", "--kind", "maintenance")
    clash += ("--asset-kind", "furnace", "--asset", "F1")
    clash += ("--starts-at", "2026-12-27T10:00:00+00:00", "--ends-at", "2026-12-27T11:00:00+00:00")
    assert actor_json(db, capsys, "sam", *clash)[0] == 1
    code, calendar = run_json(db, capsys, "schedule", "list", "--asset", "F1")
    assert code == 0
    assert [row["code"] for row in calendar["entries"]] == ["SCH-1"]
    code, risk = run_json(db, capsys, "schedule", "risk", "--as-of", "2026-12-27")
    assert code == 0
    assert risk["orders"][0]["order_code"] == "ORD-1"
    assert actor_json(db, capsys, "sam", "schedule", "cancel", "SCH-1")[0] == 0

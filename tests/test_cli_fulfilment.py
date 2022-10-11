from pathlib import Path

import pytest

from cliutil import actor_json, run_json
from meltmark.store import Store
from seed import seed_accepted_lot

Capsys = pytest.CaptureFixture[str]


def test_shipment_flow_through_cli(tmp_path: Path, capsys: Capsys) -> None:
    db = tmp_path / "cli.db"
    store = Store(db)
    seed_accepted_lot(store)
    store.close()
    add = ("shipment", "add", "--code", "SH-1", "--customer", "ACME", "--carrier", "Road Co")
    assert actor_json(db, capsys, "sam", *add)[0] == 0
    line = ("shipment", "line-add", "SH-1", "--lot", "LOT-1", "--quantity", "3")
    line += ("--packing-kg", "2")
    code, shipment = actor_json(db, capsys, "sam", *line)
    assert code == 0
    assert shipment["gross_g"] == 39_500
    dispatch = ("shipment", "dispatch", "SH-1", "--at", "2026-12-27T08:00:00+00:00")
    assert actor_json(db, capsys, "sam", *dispatch)[0] == 0
    code, report = run_json(db, capsys, "shipment", "fulfilment", "--as-of", "2027-01-15")
    assert code == 0
    assert report["orders"][0]["shipped"] == 3
    code, backorders = run_json(db, capsys, "shipment", "backorders", "--as-of", "2027-01-15")
    assert code == 0
    assert backorders["castings_owed"] == 37

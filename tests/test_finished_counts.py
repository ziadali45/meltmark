"""Finished warehouse stock in cycle counts: snapshot, variance,
second-actor approved adjustment with a movement row, and the ABC
value classification that targets counting."""

import pytest

from meltmark import count_adjust, cycle_counts, warehouse, warehouse_abc
from meltmark.errors import ConflictError
from meltmark.store import Store
from seed import ACTOR


def _stocked(foundry: Store) -> None:
    warehouse.create_bin(foundry, ACTOR, "A-01", 100, zone="A")
    warehouse.create_bin(foundry, ACTOR, "B-01", 100, zone="B")
    warehouse.putaway(foundry, ACTOR, "FS-1", "PH-100", 40, "A-01", unit_cost_cents=5000)
    warehouse.putaway(foundry, ACTOR, "FS-2", "PH-200", 10, "B-01", unit_cost_cents=2000)
    warehouse.putaway(foundry, ACTOR, "FS-3", "PH-300", 5, "B-01", unit_cost_cents=0)


def test_finished_snapshot_and_adjustment(foundry: Store) -> None:
    _stocked(foundry)
    session = cycle_counts.create_session(foundry, ACTOR, "CC-1", "finished", "2027-02-01")
    lines = {line["item_code"]: line for line in session["lines"]}
    assert lines["FS-1"]["expected_qty"] == 40
    assert lines["FS-1"]["item_kind"] == "finished_stock"
    count_adjust.record_count(foundry, ACTOR, "CC-1", "FS-1", 37)
    count_adjust.record_count(foundry, ACTOR, "CC-1", "FS-2", 10)
    count_adjust.record_count(foundry, ACTOR, "CC-1", "FS-3", 5)
    with pytest.raises(ConflictError, match="no investigation"):
        count_adjust.adjust_line(foundry, ACTOR, "CC-1", "FS-1", "pat")
    count_adjust.investigate(foundry, ACTOR, "CC-1", "FS-1", "three castings on dispatch pallet")
    with pytest.raises(ConflictError, match="cannot approve their own"):
        count_adjust.adjust_line(foundry, ACTOR, "CC-1", "FS-1", ACTOR)
    count_adjust.adjust_line(foundry, ACTOR, "CC-1", "FS-1", "pat")
    stock = warehouse.get_stock(foundry, "FS-1")
    assert stock["quantity"] == 37
    movements = [m for m in stock["movements"] if m["kind"] == "adjust"]
    assert len(movements) == 1
    assert movements[0]["quantity"] == -3
    closed = count_adjust.close_session(foundry, ACTOR, "CC-1")
    assert closed["status"] == "closed"


def test_all_kind_includes_finished(foundry: Store) -> None:
    _stocked(foundry)
    session = cycle_counts.create_session(foundry, ACTOR, "CC-2", "all", "2027-02-01")
    kinds = {line["item_kind"] for line in session["lines"]}
    assert "finished_stock" in kinds
    assert "tooling" in kinds


def test_abc_classification(foundry: Store) -> None:
    _stocked(foundry)
    report = warehouse_abc.abc_report(foundry)
    # FS-1: 200,000c of 220,000c total (90.9%); FS-2 next; FS-3 uncosted.
    assert report["total_value_cents"] == 220_000
    assert report["uncosted_lines"] == 1
    by_code = {line["code"]: line for line in report["lines"]}
    assert by_code["FS-1"]["abc_class"] == "A"
    assert by_code["FS-1"]["count_interval_days"] == 30
    assert by_code["FS-2"]["abc_class"] == "B"
    assert by_code["FS-3"]["abc_class"] == "C"
    assert report["a_bins"] == ["A-01"]
    assert report["classes"]["A"]["value_cents"] == 200_000


def test_abc_empty(store: Store) -> None:
    report = warehouse_abc.abc_report(store)
    assert report["total_lines"] == 0
    assert report["total_value_cents"] == 0
    assert report["a_bins"] == []

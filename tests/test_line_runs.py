"""Line-run spine: run summaries, per-unit spread and the
retired-line refusal shared by coating and shakeout."""

import pytest

from meltmark import coating, line_runs, shakeout
from meltmark.errors import ConflictError
from meltmark.store import Store
from seed import ACTOR


def test_summarise_runs_counts_action_verdicts() -> None:
    row = {
        "runs": [
            {"quantity": 10, "verdict": "within"},
            {"quantity": 5, "verdict": "action_required"},
            {"quantity": 3, "verdict": "watch"},
        ]
    }
    assert line_runs.summarise_runs(row, "coated_quantity") == 18
    assert row["run_count"] == 3
    assert row["action_runs"] == 1
    assert line_runs.per_unit_milli(900, 18) == 50_000
    assert line_runs.per_unit_milli(900, 0) is None


def test_retired_lines_refuse_runs_and_material(foundry: Store) -> None:
    coating.register_line(foundry, ACTOR, "CT-1", "Powder line", "powder", 60, 90)
    coating.set_line_status(foundry, ACTOR, "CT-1", "retired")
    with pytest.raises(ConflictError, match="runs closed"):
        coating.record_run(foundry, ACTOR, "CR-1", "CT-1", "P-1", 10, 75)
    with pytest.raises(ConflictError, match="material closed"):
        coating.record_material(foundry, ACTOR, "CM-1", "CT-1", 25)
    shakeout.register_line(foundry, ACTOR, "SO-1", "Shakeout", 450)
    shakeout.set_line_status(foundry, ACTOR, "SO-1", "retired")
    with pytest.raises(ConflictError, match="returns closed"):
        shakeout.record_sand_return(foundry, ACTOR, "SR-1", "SO-1", 400)

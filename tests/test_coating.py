"""Coating lines: film/cure verdicts, material cost per unit,
retired guards and bundle round-trip."""

from pathlib import Path

import pytest

from meltmark import coating
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store
from seed import ACTOR, restored


def _line(store: Store) -> None:
    coating.register_line(
        store, ACTOR, "CL-1", "Powder 1", "powder", 60, 90, cure_min_c=180, cure_max_c=200
    )


def test_run_within_windows(foundry: Store) -> None:
    _line(foundry)
    result = coating.record_run(foundry, ACTOR, "CR-1", "CL-1", "P-100", 300, 75, cure_temp_c=190)
    assert result["recorded_run"]["verdict"] == "within"
    assert result["coated_quantity"] == 300


def test_thin_film_action(foundry: Store) -> None:
    _line(foundry)
    result = coating.record_run(foundry, ACTOR, "CR-1", "CL-1", "P-100", 300, 40, cure_temp_c=190)
    assert result["recorded_run"]["verdict"] == "action_required"
    assert result["recorded_run"]["flags"] == ["film_thickness"]


def test_under_cure_action(foundry: Store) -> None:
    _line(foundry)
    result = coating.record_run(foundry, ACTOR, "CR-1", "CL-1", "P-100", 300, 75, cure_temp_c=150)
    assert result["recorded_run"]["flags"] == ["cure_temperature"]


def test_material_cost_per_unit(foundry: Store) -> None:
    _line(foundry)
    coating.record_run(foundry, ACTOR, "CR-1", "CL-1", "P-100", 1000, 75, cure_temp_c=190)
    coating.record_material(foundry, ACTOR, "CM-1", "CL-1", 50, cost_cents=12000)
    row = coating.line(foundry, "CL-1")
    assert row["material_cents_per_unit_milli"] == 12000
    report = coating.coating_report(foundry)
    assert report["material_cost_cents"] == 12000


def test_inverted_film_window_refused(foundry: Store) -> None:
    with pytest.raises(ValidationError, match="inverted"):
        coating.register_line(foundry, ACTOR, "CL-9", "Bad", "powder", 90, 60)


def test_retired_line_closed(foundry: Store) -> None:
    _line(foundry)
    coating.set_line_status(foundry, ACTOR, "CL-1", "retired")
    with pytest.raises(ConflictError, match="retired"):
        coating.record_run(foundry, ACTOR, "CR-1", "CL-1", "P-100", 10, 75)
    with pytest.raises(ConflictError, match="final"):
        coating.set_line_status(foundry, ACTOR, "CL-1", "running")


def test_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    _line(foundry)
    coating.record_run(foundry, ACTOR, "CR-1", "CL-1", "P-100", 300, 75, cure_temp_c=190)
    coating.record_material(foundry, ACTOR, "CM-1", "CL-1", 20, cost_cents=5000)
    with restored(foundry, tmp_path) as fresh:
        row = coating.line(fresh, "CL-1")
        assert row["coated_quantity"] == 300
        assert row["material_cost_cents"] == 5000
        assert row["runs"][0]["verdict"] == "within"

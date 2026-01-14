"""Moulding flasks: use life, inspection clock, cost per
use and the fleet report."""

from pathlib import Path

import pytest

from meltmark import flasks
from meltmark.errors import ValidationError
from meltmark.store import Store
from seed import ACTOR, restored


def test_flask_life_and_inspection_due(foundry: Store) -> None:
    flasks.create_flask(foundry, ACTOR, "FL-1", "steel", 800, 600, 200, 2000, cost_cents=90_000)
    flasks.set_flask_status(foundry, ACTOR, "FL-1", "in_use")
    flask = flasks.record_uses(foundry, ACTOR, "USE-1", "FL-1", "M-9", 260)
    assert flask["uses_done"] == 260
    assert flask["inspection_due"] is True
    flask = flasks.record_event(foundry, ACTOR, "EV-1", "FL-1", "inspect", cost_cents=1200)
    assert flask["inspection_due"] is False
    assert flask["cost_per_use_milli_cents"] == 350_769
    assert flask["footprint_mm2"] == 480_000


def test_retired_flask_cannot_mould_or_return(foundry: Store) -> None:
    flasks.create_flask(foundry, ACTOR, "FL-1", "wood", 600, 500, 150, 500)
    flasks.set_flask_status(foundry, ACTOR, "FL-1", "retired")
    with pytest.raises(ValidationError, match="cannot mould"):
        flasks.record_uses(foundry, ACTOR, "USE-1", "FL-1", "M-9", 10)
    with pytest.raises(ValidationError, match="cannot return"):
        flasks.set_flask_status(foundry, ACTOR, "FL-1", "spare")


def test_report_census_and_flags(foundry: Store) -> None:
    flasks.create_flask(foundry, ACTOR, "FL-1", "steel", 800, 600, 200, 100, cost_cents=50_000)
    flasks.create_flask(foundry, ACTOR, "FL-2", "aluminium", 700, 500, 180, 1000)
    flasks.record_uses(foundry, ACTOR, "USE-1", "FL-1", "M-9", 130)
    flasks.record_uses(foundry, ACTOR, "USE-2", "FL-2", "M-9", 300)
    report = flasks.report(foundry)
    assert report["flasks"] == 2
    assert report["total_uses"] == 430
    assert report["over_rated_life"] == ["FL-1"]
    assert report["inspection_due"] == ["FL-2"]
    assert report["by_material"]["steel"]["uses_done"] == 130


def test_flasks_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    flasks.create_flask(foundry, ACTOR, "FL-1", "steel", 800, 600, 200, 2000)
    flasks.record_uses(foundry, ACTOR, "USE-1", "FL-1", "M-9", 125)
    flasks.record_event(foundry, ACTOR, "EV-1", "FL-1", "weld", cost_cents=4000)
    with restored(foundry, tmp_path) as fresh:
        flask = flasks.get_flask(fresh, "FL-1")
        assert flask["uses_done"] == 125
        assert flask["upkeep_cents"] == 4000

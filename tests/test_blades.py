"""Saw blades: cut life, sharpening, cost per cut and the
fleet report."""

from pathlib import Path

import pytest

from meltmark import blades
from meltmark.errors import ValidationError
from meltmark.store import Store
from seed import ACTOR, restored


def test_blade_life_and_cost_per_cut(foundry: Store) -> None:
    blades.create_blade(foundry, ACTOR, "BL-1", "band", 350, 1000, teeth=64, cost_cents=20_000)
    blades.set_blade_status(foundry, ACTOR, "BL-1", "in_use")
    blades.record_cuts(foundry, ACTOR, "CUT-1", "BL-1", "P-9", 400, material="cast iron")
    blades.set_blade_status(foundry, ACTOR, "BL-1", "sharpening")
    blade = blades.record_event(foundry, ACTOR, "EV-1", "BL-1", "sharpen", cost_cents=1500)
    assert blade["status"] == "spare"
    assert blade["cuts_done"] == 400
    assert blade["life_used_bp"] == 4000
    assert blade["cuts_remaining"] == 600
    assert blade["cost_per_cut_milli_cents"] == 53_750
    assert blade["cuts_per_sharpening"] == 200


def test_scrapped_blade_cannot_cut_or_return(foundry: Store) -> None:
    blades.create_blade(foundry, ACTOR, "BL-1", "circular", 300, 500)
    blades.set_blade_status(foundry, ACTOR, "BL-1", "scrapped")
    with pytest.raises(ValidationError, match="cannot cut"):
        blades.record_cuts(foundry, ACTOR, "CUT-1", "BL-1", "P-9", 10)
    with pytest.raises(ValidationError, match="cannot return"):
        blades.set_blade_status(foundry, ACTOR, "BL-1", "spare")
    with pytest.raises(ValidationError, match="is scrapped"):
        blades.record_event(foundry, ACTOR, "EV-1", "BL-1", "sharpen")


def test_report_census_and_life_flags(foundry: Store) -> None:
    blades.create_blade(foundry, ACTOR, "BL-1", "band", 350, 100, cost_cents=10_000)
    blades.create_blade(foundry, ACTOR, "BL-2", "abrasive", 400, 200, cost_cents=5000)
    blades.record_cuts(foundry, ACTOR, "CUT-1", "BL-1", "P-9", 120)
    blades.record_cuts(foundry, ACTOR, "CUT-2", "BL-2", "P-9", 170)
    report = blades.report(foundry)
    assert report["blades"] == 2
    assert report["total_cuts"] == 290
    assert report["over_rated_life"] == ["BL-1"]
    assert report["nearing_rated_life"] == ["BL-2"]
    assert report["by_kind"]["band"]["cost_per_cut_milli_cents"] == 83_333


def test_blades_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    blades.create_blade(foundry, ACTOR, "BL-1", "band", 350, 1000, cost_cents=20_000)
    blades.record_cuts(foundry, ACTOR, "CUT-1", "BL-1", "P-9", 250)
    blades.record_event(foundry, ACTOR, "EV-1", "BL-1", "inspect", cost_cents=300)
    with restored(foundry, tmp_path) as fresh:
        blade = blades.get_blade(fresh, "BL-1")
        assert blade["cuts_done"] == 250
        assert blade["upkeep_cents"] == 300

"""Stopper rods: heat service, plug verdicts retiring the
rod, and replacement-due reporting."""

from pathlib import Path

import pytest

from meltmark import rods
from meltmark.errors import ValidationError
from meltmark.store import Store
from seed import ACTOR, restored


def test_heat_service_and_retirement(foundry: Store) -> None:
    rods.create_rod(foundry, ACTOR, "ROD-1", "graphite", 3)
    rod = rods.record_heat(foundry, ACTOR, "RH-1", "ROD-1", "HEAT-1", "sound")
    assert rod["status"] == "installed"
    assert rod["heats_remaining"] == 2
    rod = rods.record_heat(foundry, ACTOR, "RH-2", "ROD-1", "HEAT-2", "cracked")
    assert rod["status"] == "retired"
    with pytest.raises(ValidationError, match="retired"):
        rods.record_heat(foundry, ACTOR, "RH-3", "ROD-1", "HEAT-3", "sound")


def test_report_replacement_due(foundry: Store) -> None:
    rods.create_rod(foundry, ACTOR, "ROD-1", "zirconia", 1)
    rods.record_heat(foundry, ACTOR, "RH-1", "ROD-1", "HEAT-1", "worn")
    report = rods.report(foundry)
    assert report["replacement_due"] == ["ROD-1"]


def test_rod_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    rods.create_rod(foundry, ACTOR, "ROD-1", "fused_silica", 5)
    rods.record_heat(foundry, ACTOR, "RH-1", "ROD-1", "HEAT-1", "sound")
    with restored(foundry, tmp_path) as fresh:
        rod = rods.get_rod(fresh, "ROD-1")
        assert rod["heats_served"] == 1

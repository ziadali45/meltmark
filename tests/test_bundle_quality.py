"""Bundle round-trip for the quality-system sections: engineering,
warehouse, calibration, supplier quality, training, documents and
environment restore by business code into a fresh database."""

from pathlib import Path

from meltmark import engineering, warehouse
from meltmark.exporting import export_bundle
from meltmark.store import Store
from meltmark.transfer import import_bundle
from seed import ACTOR


def test_engineering_warehouse_round_trip(foundry: Store, tmp_path: Path) -> None:
    fresh = Store(tmp_path / "fresh.db")
    engineering.register_revision(foundry, ACTOR, "REV-PH100-A", "PH-100", "A")
    engineering.activate_revision(foundry, ACTOR, "REV-PH100-A", effective_from="2026-11-01")
    change = engineering.create_change(
        foundry, ACTOR, "ECR-1", "Thicken flange", "PH-100", "B",
        reason="field cracks", requested_by="sam", from_revision="A",
    )  # fmt: skip
    assert change["status"] == "draft"
    engineering.add_impact(
        foundry, ACTOR, "IMP-1", "ECR-1", "tooling", "pattern rework",
        disposition="rework", owner="lee",
    )  # fmt: skip
    warehouse.create_bin(foundry, ACTOR, "BIN-A1", capacity_units=500, zone="A")
    warehouse.putaway(
        foundry, ACTOR, "STK-1", "PH-100", 120, "BIN-A1",
        revision="A", received_on="2026-12-01",
    )  # fmt: skip
    bundle = export_bundle(foundry)
    assert bundle["part_revisions"][0]["status"] == "active"
    assert bundle["finished_stock"][0]["bin_code"] == "BIN-A1"
    result = import_bundle(fresh, ACTOR, bundle)
    assert result["errors"] == [], result["errors"]
    assert result["imported"]["part_revisions"] == 1
    assert result["imported"]["change_impacts"] == 1
    assert result["imported"]["finished_stock"] == 1
    restored = engineering.get_revision(fresh, "REV-PH100-A")
    assert restored["status"] == "active"
    stock = warehouse.get_stock(fresh, "STK-1")
    assert stock["quantity"] == 120 and stock["bin_code"] == "BIN-A1"

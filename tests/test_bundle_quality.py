"""Bundle round-trip for the quality-system sections: engineering,
warehouse, calibration, supplier quality, training, documents and
environment restore by business code into a fresh database."""

from pathlib import Path

from meltmark import engineering, warehouse
from meltmark.exporting import export_bundle
from meltmark.store import Store
from meltmark.transfer import import_bundle
from seed import ACTOR


def _fresh(tmp_path: Path) -> Store:
    """A clean database to restore the bundle into."""
    return Store(tmp_path / "fresh.db")


def _round_trip(foundry: Store, fresh: Store) -> dict:
    """Export and re-import, asserting a clean partial-free result."""
    result = import_bundle(fresh, ACTOR, export_bundle(foundry))
    assert result["errors"] == [], result["errors"]
    return result


def test_engineering_warehouse_round_trip(foundry: Store, tmp_path: Path) -> None:
    fresh = _fresh(tmp_path)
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


def test_calibration_supplier_round_trip(foundry: Store, tmp_path: Path) -> None:
    from meltmark import calibration, supplier_quality, suppliers

    fresh = _fresh(tmp_path)
    calibration.register_instrument(
        foundry, ACTOR, "PYR-1", "Pouring pyrometer", "pyrometer", 5000, 90, unit="C"
    )
    calibration.record_calibration(
        foundry, ACTOR, "CAL-1", "PYR-1", 1_400_000, 1_402_000,
        calibrated_on="2026-12-01", provider="CalLab", certificate="CERT-1",
    )  # fmt: skip
    suppliers.create_supplier(foundry, ACTOR, "SUP-1", "Scrap Co")
    supplier_quality.record_audit(
        foundry, ACTOR, "AUD-1", "SUP-1", 8800, "pass", audited_on="2026-11-15", auditor="lee"
    )
    supplier_quality.approve_supplier(
        foundry, ACTOR, "APR-S1", "SUP-1", approved_on="2026-11-16", expires_on="2027-11-16"
    )
    supplier_quality.open_corrective_action(
        foundry, ACTOR, "CAR-1", "SUP-1", "Wet scrap", "moisture over limit", owner="sam"
    )
    result = _round_trip(foundry, fresh)
    assert result["imported"]["calibrations"] == 1
    assert result["imported"]["supplier_approvals"] == 1
    instrument = calibration.get_instrument(fresh, "PYR-1")
    assert instrument["status"] == "active" and instrument["next_due_on"] is not None
    approval = supplier_quality.get_approval(fresh, "APR-S1")
    assert approval["supplier_code"] == "SUP-1"


def test_training_document_round_trip(foundry: Store, tmp_path: Path) -> None:
    from meltmark import crew, documents, training

    fresh = _fresh(tmp_path)
    crew.create_employee(foundry, ACTOR, "EMP-1", "Lee", "fettler", 120)
    training.create_course(foundry, ACTOR, "CRS-GRIND", "Grinding safety", "inspection", 365)
    training.record_training(
        foundry, ACTOR, "TRN-1", "EMP-1", "CRS-GRIND", completed_on="2026-12-01"
    )
    training.require_course_for_operation(foundry, ACTOR, "REQ-1", "grinding", "CRS-GRIND")
    documents.create_document(
        foundry, ACTOR, "WI-1", "WI-GRIND", "A", "Grinding instruction",
        "work_instruction", owner="sam",
    )  # fmt: skip
    documents.approve_document(foundry, ACTOR, "WI-1", "lee", "APR-1")
    documents.link_document(foundry, ACTOR, "LNK-1", "WI-1", "route_step", "grinding")
    documents.record_usage(foundry, ACTOR, "USE-1", "WI-1", "lee")
    result = _round_trip(foundry, fresh)
    assert result["imported"]["training_records"] == 1
    assert result["imported"]["document_usage"] == 1
    record = training.get_training_record(fresh, "TRN-1")
    assert record["employee_code"] == "EMP-1" and record["expires_on"] is not None
    current = documents.current_document(fresh, "WI-GRIND")
    assert current is not None and current["code"] == "WI-1"


def test_environment_round_trip(foundry: Store, tmp_path: Path) -> None:
    from meltmark import environment

    fresh = _fresh(tmp_path)
    environment.record_waste(
        foundry, ACTOR, "WST-1", "slag", 2_500_000, "contractor",
        disposal_cost_cents=12_500, recorded_on="2026-12-10",
    )  # fmt: skip
    environment.record_utility(
        foundry, ACTOR, "UTL-1", "water", 45_000_000, "litre",
        "2026-12-01", "2026-12-31", meter="W-MAIN",
    )  # fmt: skip
    environment.set_target(foundry, ACTOR, "TGT-1", "slag", 2_000_000, unit="g")
    result = _round_trip(foundry, fresh)
    assert result["imported"]["waste_records"] == 1
    assert result["imported"]["environmental_targets"] == 1
    report = environment.environmental_report(fresh, "2026-12-01", "2026-12-31")
    assert report["total_waste_g"] == 2_500_000
    assert report["targets_breached"] == ["slag"]


def test_older_bundle_imports_with_empty_quality_sections(tmp_path: Path) -> None:
    fresh = _fresh(tmp_path)
    result = import_bundle(fresh, ACTOR, {"version": 5, "audit": []})
    assert result["errors"] == [] and result["imported"]["part_revisions"] == 0
    assert result["imported"]["waste_records"] == 0
    bundle = export_bundle(fresh)
    assert bundle["version"] == 6 and bundle["controlled_documents"] == []

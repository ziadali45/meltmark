from pathlib import Path

from meltmark import (
    crew,
    exporting,
    lab,
    molds,
    rma,
    safety,
    sand,
    shipments,
    transfer,
)
from meltmark.store import Store
from seed import ACTOR, seed_accepted_lot, seed_foundry


def seed_depth(store: Store) -> None:
    seed_foundry(store, melt_heat=True)
    sand.create_batch(
        store,
        ACTOR,
        "SAND-1",
        "Green sand",
        "green",
        moisture_bp=(280, 420),
        permeability=(70, 150),
        green_strength_dkpa=(850, 1_450),
        clay_bp=(750, 1_250),
        cost_cents_per_kg=4,
    )
    sand.record_event(store, ACTOR, "SE-1", "SAND-1", "prepare", 300_000)
    sand.record_test(store, ACTOR, "ST-1", "SAND-1", 350, 110, 1_150, 1_000)
    molds.create_mold(store, ACTOR, "M-9", "ORD-1")
    sand.consume_for_mold(store, ACTOR, "M-9", "SAND-1", 180_000)
    lab.record_reading(store, ACTOR, "SR-1", "H-1", "final", {"C": 34_000, "Si": 21_000})
    lab.decide_heat(store, ACTOR, "HD-1", "H-1", "released")
    crew.create_employee(store, ACTOR, "EMP-1", "Pat Melter", "melter", 50)
    crew.certify_skill(store, ACTOR, "EMP-1", "pouring", level=2, certified_until="2027-12-31")
    crew.create_shift(store, ACTOR, "DAY", "Day shift", 360, 840)
    crew.roster_employee(store, ACTOR, "R-1", "EMP-1", "DAY", "2026-12-26")
    crew.book_labour(store, ACTOR, "LB-1", "EMP-1", "heat", "H-1", 120, "2026-12-26")
    safety.record_incident(store, ACTOR, "INC-1", "near_miss", "medium", "Spill contained")
    safety.create_permit(
        store, ACTOR, "PER-1", "Stack", "environmental", "2026-01-01", "2027-12-31"
    )
    safety.record_emissions(
        store, ACTOR, "EM-1", "particulates", 42_500, 50_000, permit_code="PER-1"
    )
    safety.schedule_inspection(store, ACTOR, "EI-1", "ppe", "RESP-1", "2027-01-15")


def test_depth_bundle_round_trip(store: Store, tmp_path: Path) -> None:
    seed_depth(store)
    bundle = exporting.export_bundle(store)
    assert bundle["version"] == exporting.BUNDLE_VERSION == 9
    fresh = Store(tmp_path / "fresh.db")
    try:
        result = transfer.import_bundle(fresh, "sam", bundle)
        assert result["errors"] == []
        assert result["imported"]["sand_batches"] == 1
        assert result["imported"]["employees"] == 1
        assert result["imported"]["permits"] == 1
        again = exporting.export_bundle(fresh)
        for section in (
            "sand_batches",
            "sand_tests",
            "sand_events",
            "mold_sand_consumption",
            "spectrometer_readings",
            "heat_decisions",
            "employees",
            "shifts",
            "shift_rosters",
            "labour_bookings",
            "incidents",
            "permits",
            "emissions_readings",
            "equipment_inspections",
        ):
            assert again[section] == bundle[section], section
        assert sand.get_batch(fresh, "SAND-1")["stock_g"] == 120_000
        assert crew.get_employee(fresh, "EMP-1")["skills"][0]["skill"] == "pouring"
        assert lab.heat_lab_status(fresh, "H-1")["pour_blocked"] is False
    finally:
        fresh.close()


def test_returns_bundle_round_trip(store: Store, tmp_path: Path) -> None:
    seed_accepted_lot(store)
    shipments.create_shipment(store, ACTOR, "SH-1", "ACME")
    shipments.add_shipment_line(store, ACTOR, "SH-1", "LOT-1", 4)
    shipments.dispatch_shipment(store, ACTOR, "SH-1", at="2026-12-27T08:00:00+00:00")
    rma.authorise_return(store, ACTOR, "RMA-1", "SH-1", {"LOT-1": 1}, "crack")
    rma.receive_return(store, ACTOR, "RMA-1", {"LOT-1": 1})
    rma.set_disposition(store, ACTOR, "RMA-1", "LOT-1", "credit", credit_note_code="CN-1")
    bundle = exporting.export_bundle(store)
    fresh = Store(tmp_path / "fresh.db")
    try:
        # Pre-existing audit rows must survive the import (append-only).
        fresh.audit("keeper", "note", "system", "KEEP")
        result = transfer.import_bundle(fresh, "sam", bundle)
        assert result["errors"] == []
        assert result["imported"]["customer_returns"] == 1
        restored = rma.get_return(fresh, "RMA-1")
        assert restored["lines"][0]["credit_note_code"] == "CN-1"
        assert restored["lines"][0]["disposition"] == "credit"
        keepers = fresh.rows("SELECT * FROM audit WHERE entity_code = 'KEEP'")
        assert len(keepers) == 1
    finally:
        fresh.close()


def test_older_bundles_still_import(store: Store, tmp_path: Path) -> None:
    seed_foundry(store)
    bundle = exporting.export_bundle(store)
    for version in (1, 2, 3):
        older = {
            key: value
            for key, value in bundle.items()
            if key in ("alloys", "customers", "tooling", "furnaces", "orders", "heats")
        }
        older["version"] = version
        fresh = Store(tmp_path / f"v{version}.db")
        try:
            result = transfer.import_bundle(fresh, "sam", older)
            assert result["errors"] == []
            assert result["imported"]["alloys"] == 1
        finally:
            fresh.close()

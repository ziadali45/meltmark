"""Fire extinguishers: check verdict bands, due clocks,
refill returning a discharged unit, overdue report."""

import pytest

from meltmark import extinguishers
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store
from seed import ACTOR, restored


def _unit(store: Store, code: str = "FE-1", location: str = "Melt shop") -> None:
    extinguishers.create_extinguisher(
        store, ACTOR, code, location, "powder", 6000, manufactured_on="2024-01-15"
    )


def test_check_verdict_bands() -> None:
    assert extinguishers.check_verdict(6000, 6000, True, True) == "pass"
    assert extinguishers.check_verdict(6000, 5650, True, True) == "watch"
    assert extinguishers.check_verdict(6000, 5300, True, True) == "fail"
    assert extinguishers.check_verdict(6000, 6000, False, True) == "fail"
    assert extinguishers.check_verdict(6000, 6000, True, False) == "fail"
    assert extinguishers.weight_loss_bp(6000, 5700) == 500


def test_due_clocks_run_from_manufacture_then_service(foundry: Store) -> None:
    _unit(foundry)
    unit = extinguishers.get_extinguisher(foundry, "FE-1")
    assert unit["check_due_on"] == "2024-02-15"
    assert unit["annual_due_on"] == "2025-01-14"
    assert unit["pressure_test_due_on"] == "2029-01-14"
    extinguishers.record_check(foundry, ACTOR, "CHK-1", "FE-1", 5980, checked_on="2026-06-01")
    extinguishers.record_service(
        foundry, ACTOR, "SVC-1", "FE-1", "annual", cost_cents=4500, serviced_on="2026-06-02"
    )
    unit = extinguishers.get_extinguisher(foundry, "FE-1")
    assert unit["check_due_on"] == "2026-07-02"
    assert unit["annual_due_on"] == "2027-06-02"
    assert unit["latest_verdict"] == "pass"
    assert unit["service_cost_cents"] == 4500


def test_refill_returns_discharged_unit(foundry: Store) -> None:
    _unit(foundry)
    extinguishers.set_extinguisher_status(foundry, ACTOR, "FE-1", "discharged")
    unit = extinguishers.record_service(foundry, ACTOR, "SVC-9", "FE-1", "refill")
    assert unit["status"] == "in_service"
    extinguishers.set_extinguisher_status(foundry, ACTOR, "FE-1", "retired")
    with pytest.raises(ConflictError, match="is retired"):
        extinguishers.record_check(foundry, ACTOR, "CHK-9", "FE-1", 6000)
    with pytest.raises(ValidationError, match="kind must be one of"):
        extinguishers.create_extinguisher(foundry, ACTOR, "FE-2", "Stores", "sand", 6000)


def test_report_names_overdue_and_failed(foundry: Store) -> None:
    _unit(foundry)
    _unit(foundry, "FE-2", "Stores")
    extinguishers.record_check(
        foundry, ACTOR, "CHK-2", "FE-2", 6000, pressure_ok=False, checked_on="2026-01-01"
    )
    report = extinguishers.report(foundry, as_of="2026-06-01")
    assert report["units"] == 2
    assert report["failed_checks"] == ["FE-2"]
    assert report["never_checked"] == ["FE-1"]
    assert report["check_overdue"] == ["FE-1", "FE-2"]
    assert report["annual_overdue"] == ["FE-1", "FE-2"]
    assert report["pressure_test_overdue"] == []
    assert report["by_location"] == [
        {"location": "Melt shop", "units": 1},
        {"location": "Stores", "units": 1},
    ]


def test_extinguisher_bundle_round_trip(foundry: Store, tmp_path) -> None:  # type: ignore[no-untyped-def]
    _unit(foundry)
    extinguishers.record_check(foundry, ACTOR, "CHK-1", "FE-1", 5900, checked_on="2026-06-01")
    with restored(foundry, tmp_path) as fresh:
        unit = extinguishers.get_extinguisher(fresh, "FE-1")
        assert unit["latest_weight_g"] == 5900
        assert unit["checks"][0]["verdict"] == "pass"

"""Special characteristics: declaration rules, coverage report,
bundle round-trip."""

from pathlib import Path

import pytest

from meltmark import characteristics
from meltmark.errors import ValidationError
from meltmark.store import Store
from seed import ACTOR, bundle_round_trip


def test_critical_needs_real_control(store: Store) -> None:
    with pytest.raises(ValidationError, match="record review"):
        characteristics.create_characteristic(
            store,
            ACTOR,
            "SC-1",
            "PH-100",
            "Bore diameter",
            "critical",
            "record_review",
            "stop_and_contain",
        )


def test_register_and_report(foundry: Store) -> None:
    report = characteristics.characteristic_report(foundry)
    assert report["ordered_parts_without_critical"] == ["PH-100"]
    created = characteristics.create_characteristic(
        foundry,
        ACTOR,
        "SC-1",
        "PH-100",
        "Bore diameter",
        "critical",
        "spc",
        "stop_and_contain",
        specification="50.00 +/- 0.05 mm",
        source="drawing rev C",
    )
    assert created["status"] == "active"
    report = characteristics.characteristic_report(foundry)
    assert report["ordered_parts_without_critical"] == []
    assert report["active_total"] == 1
    assert report["by_control_method"][0]["control_method"] == "spc"
    retired = characteristics.set_status(foundry, ACTOR, "SC-1", "retired")
    assert retired["status"] == "retired"
    assert characteristics.characteristic_report(foundry)["active_total"] == 0


def test_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    characteristics.create_characteristic(
        foundry,
        ACTOR,
        "SC-1",
        "PH-100",
        "Bore diameter",
        "significant",
        "measurement",
        "adjust_process",
    )
    fresh = bundle_round_trip(foundry, tmp_path)
    try:
        row = characteristics.get_characteristic(fresh, "SC-1")
        assert row["class"] == "significant"
        assert row["control_method"] == "measurement"
    finally:
        fresh.close()

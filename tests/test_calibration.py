"""Instrument calibration: due states, out-of-tolerance quarantine,
impact since last good calibration, sign-off blocking."""

import pytest

from meltmark import calibration
from meltmark.errors import ConflictError
from meltmark.store import Store
from seed import ACTOR


def test_instrument_due_states(foundry: Store) -> None:
    pyro = calibration.register_instrument(
        foundry, ACTOR, "PYRO-1", "Furnace pyrometer", "pyrometer", 5000, 90,
        unit="C", location="F1", last_calibrated_on="2026-10-01",
    )  # fmt: skip
    assert pyro["next_due_on"] == "2026-12-30"
    assert calibration.get_instrument(foundry, "PYRO-1", "2026-12-25")["state"] == "due_soon"
    overdue = calibration.get_instrument(foundry, "PYRO-1", "2027-01-15")
    assert overdue["state"] == "overdue" and overdue["days_overdue"] == 16
    calibration.register_instrument(
        foundry, ACTOR, "SCALE-1", "Charge scale", "scale", 2000, 180, unit="kg"
    )
    assert calibration.get_instrument(foundry, "SCALE-1")["state"] == "never_calibrated"
    codes = [i["code"] for i in calibration.list_instruments(foundry, as_of="2026-12-25")]
    assert codes[0] == "SCALE-1"  # never calibrated sorts first
    assert calibration.list_instruments(foundry, kind="pyrometer")[0]["code"] == "PYRO-1"


def test_calibration_verdicts_and_quarantine(foundry: Store) -> None:
    calibration.register_instrument(
        foundry, ACTOR, "PYRO-1", "Pyrometer", "pyrometer", 5000, 90, unit="C"
    )
    with pytest.raises(ConflictError, match="never_calibrated"):
        calibration.require_calibrated(foundry, "PYRO-1", "2026-12-25")
    passed = calibration.record_calibration(
        foundry, ACTOR, "CAL-1", "PYRO-1", 1_400_000, 1_403_000, calibrated_on="2026-10-01"
    )
    assert passed["verdict"] == "pass" and passed["as_found_error_milli"] == 3000
    assert calibration.require_calibrated(foundry, "PYRO-1", "2026-12-25")["code"] == "PYRO-1"
    adjusted = calibration.record_calibration(
        foundry, ACTOR, "CAL-2", "PYRO-1", 1_400_000, 1_412_000, 1_401_000,
        calibrated_on="2026-12-20", provider="CalLab", certificate="CERT-9",
    )  # fmt: skip
    assert adjusted["verdict"] == "adjusted" and adjusted["out_of_tolerance"] is True
    failed = calibration.record_calibration(
        foundry, ACTOR, "CAL-3", "PYRO-1", 1_400_000, 1_420_000, calibrated_on="2026-12-24"
    )
    assert failed["verdict"] == "fail"
    assert calibration.get_instrument(foundry, "PYRO-1")["state"] == "quarantined"
    with pytest.raises(ConflictError, match="quarantined"):
        calibration.require_calibrated(foundry, "PYRO-1", "2026-12-25")
    history = calibration.calibration_history(foundry, "PYRO-1")
    assert [h["verdict"] for h in history] == ["pass", "adjusted", "fail"]


def test_impact_report_since_last_good(foundry: Store) -> None:
    # Seed heat H-1 was created today; a good calibration long ago
    # makes it suspect after a later failure.
    calibration.register_instrument(
        foundry, ACTOR, "PYRO-1", "Pyrometer", "pyrometer", 5000, 90, unit="C"
    )
    calibration.record_calibration(
        foundry, ACTOR, "CAL-1", "PYRO-1", 1_400_000, 1_401_000, calibrated_on="2026-09-01"
    )
    calibration.record_calibration(
        foundry, ACTOR, "CAL-2", "PYRO-1", 1_400_000, 1_430_000, calibrated_on="2026-12-24"
    )
    impact = calibration.impact_report(foundry, "PYRO-1")
    assert impact["last_good_calibration_on"] == "2026-09-01"
    assert impact["latest_verdict"] == "fail" and impact["state"] == "quarantined"
    assert impact["relevant_records"] == "heats"
    assert "H-1" in [h["code"] for h in impact["suspect"]]
    report = calibration.calibration_report(foundry, "2026-12-25")
    assert report["quarantined"] == ["PYRO-1"]
    assert report["verdicts"] == {"fail": 1, "pass": 1}


def test_history_derives_errors_for_every_row(foundry: Store) -> None:
    calibration.register_instrument(
        foundry, ACTOR, "PYRO-9", "Pyrometer", "pyrometer", 5000, 90, unit="C"
    )
    calibration.record_calibration(
        foundry, ACTOR, "CAL-A", "PYRO-9", 1_400_000, 1_403_000, calibrated_on="2026-10-01"
    )
    calibration.record_calibration(
        foundry, ACTOR, "CAL-B", "PYRO-9", 1_400_000, 1_412_000, 1_401_000,
        calibrated_on="2026-12-20",
    )  # fmt: skip
    history = calibration.calibration_history(foundry, "PYRO-9")
    assert [row["code"] for row in history] == ["CAL-A", "CAL-B"]
    assert history[0]["as_found_error_milli"] == 3000
    assert history[0]["out_of_tolerance"] is False
    assert history[1]["as_found_error_milli"] == 12_000
    assert history[1]["as_left_error_milli"] == 1000
    assert history[1]["out_of_tolerance"] is True
    assert history[1]["instrument_code"] == "PYRO-9"
    assert history[1]["unit"] == "C"

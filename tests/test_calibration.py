"""Instrument calibration: due states, out-of-tolerance quarantine,
impact since last good calibration, sign-off blocking."""

from meltmark import calibration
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

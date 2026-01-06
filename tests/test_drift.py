"""Calibration drift: drift steps between visits, tolerance
use, interval recommendation and the fleet report."""

from meltmark import drift
from meltmark.store import Store


def _instrument(store: Store, code: str, tolerance: int, interval: int) -> int:
    cursor = store.conn.execute(
        "INSERT INTO instruments (code, name, kind, tolerance_milli, "
        "interval_days, status, actor, created_at) VALUES (?, ?, 'scale', "
        "?, ?, 'active', 'test', '2026-01-01T00:00:00+00:00')",
        (code, code, tolerance, interval),
    )
    store.conn.commit()
    return int(cursor.lastrowid or 0)


def _calibration(
    store: Store,
    code: str,
    instrument_id: int,
    on: str,
    as_found: int,
    as_left: int,
) -> None:
    store.conn.execute(
        "INSERT INTO calibrations (code, instrument_id, calibrated_on, "
        "due_on, reference_milli, as_found_milli, as_left_milli, verdict, "
        "actor, created_at) VALUES (?, ?, ?, ?, 100000, ?, ?, 'pass', "
        "'test', '2026-01-01T00:00:00+00:00')",
        (code, instrument_id, on, on, 100_000 + as_found, 100_000 + as_left),
    )
    store.conn.commit()


def test_drift_steps_and_rate(store: Store) -> None:
    instrument = _instrument(store, "SC-1", 1000, 90)
    _calibration(store, "CAL-1", instrument, "2026-01-01", 100, 0)
    _calibration(store, "CAL-2", instrument, "2026-04-01", 450, 50)
    _calibration(store, "CAL-3", instrument, "2026-06-30", 800, 0)
    points = drift.calibration_points(store)["SC-1"]
    steps = drift.drift_steps(points)
    assert [step["drift_milli"] for step in steps] == [450, 750]
    assert steps[0]["days"] == 90
    assert drift.drift_rate_milli_per_30d(points) == 200
    assert drift.tolerance_use_bp(points) == 8000
    assert drift.out_of_tolerance(points) == 0


def test_interval_shortens_when_drift_eats_tolerance(store: Store) -> None:
    instrument = _instrument(store, "SC-1", 1000, 90)
    _calibration(store, "CAL-1", instrument, "2026-01-01", 0, 0)
    _calibration(store, "CAL-2", instrument, "2026-04-01", 1400, 0)
    points = drift.calibration_points(store)["SC-1"]
    assert drift.out_of_tolerance(points) == 1
    assert drift.recommended_interval_days(points) == 45
    assert drift.days_to_tolerance(points) == 64


def test_stable_instrument_may_lengthen(store: Store) -> None:
    instrument = _instrument(store, "TH-1", 2000, 180)
    _calibration(store, "CAL-1", instrument, "2026-01-01", 10, 0)
    _calibration(store, "CAL-2", instrument, "2026-06-30", 60, 0)
    report = drift.report(store)
    assert report["instruments"] == 1
    assert report["may_lengthen_interval"] == ["TH-1"]
    assert report["shorten_interval"] == []
    assert report["out_of_tolerance_visits"] == 0


def test_single_calibration_has_no_drift(store: Store) -> None:
    instrument = _instrument(store, "TH-1", 2000, 180)
    _calibration(store, "CAL-1", instrument, "2026-01-01", 10, 0)
    profiles = drift.instrument_profiles(store)
    assert profiles[0]["drift_rate_milli_per_30d"] is None
    assert profiles[0]["recommended_interval_days"] is None
    assert profiles[0]["days_to_tolerance"] is None

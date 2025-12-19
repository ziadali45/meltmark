"""Reliability analytics: MTBF/MTTR/availability from
breakdown history, Weibull failure mode, repeat offenders."""

from meltmark import reliability
from meltmark.store import Store


def _breakdown(store: Store, code: str, asset: str, day: str, downtime: int) -> None:
    store.conn.execute(
        "INSERT INTO work_orders (code, asset_kind, asset_code, kind, title, status, "
        "completed_at, downtime_minutes, created_at) VALUES (?, 'furnace', ?, 'breakdown', "
        "'Bearing failure', 'completed', ?, ?, ?)",
        (code, asset, f"{day}T08:00:00+00:00", downtime, f"{day}T08:00:00+00:00"),
    )
    store.conn.commit()


def test_mtbf_mttr_availability(foundry: Store) -> None:
    _breakdown(foundry, "WO-1", "F1", "2026-01-01", 600)
    _breakdown(foundry, "WO-2", "F1", "2026-01-31", 300)
    _breakdown(foundry, "WO-3", "F1", "2026-03-02", 900)
    failures = reliability.failure_history(foundry)["F1"]
    assert reliability.gaps_days(failures) == [30, 30]
    assert reliability.mtbf_milli_days(failures) == 30_000
    assert reliability.mttr_milli_minutes(failures) == 600_000
    # 60 days window, 1800 downtime minutes of 86400.
    assert reliability.availability_bp(failures) == 9791
    assert reliability.repeat_failures(failures) == 3


def test_single_failure_has_no_mtbf(foundry: Store) -> None:
    _breakdown(foundry, "WO-1", "F1", "2026-01-01", 120)
    failures = reliability.failure_history(foundry)["F1"]
    assert reliability.mtbf_milli_days(failures) is None
    assert reliability.availability_bp(failures) is None
    assert reliability.weibull_beta_milli(failures) is None
    assert reliability.failure_mode(None) == "insufficient_history"
    assert reliability.failure_mode(500) == "infant_mortality"
    assert reliability.failure_mode(1000) == "random"
    assert reliability.failure_mode(2500) == "wear_out"


def test_weibull_beta_reads_gap_pattern(foundry: Store) -> None:
    # Tightening gaps: wear-out signature, beta above one.
    for index, day in enumerate(
        ["2025-01-01", "2025-07-01", "2025-11-01", "2026-01-15", "2026-02-20", "2026-03-15"]
    ):
        _breakdown(foundry, f"WO-W{index}", "F1", day, 240)
    failures = reliability.failure_history(foundry)["F1"]
    beta = reliability.weibull_beta_milli(failures)
    assert beta is not None
    assert reliability.failure_mode(beta) in ("random", "wear_out")


def test_report_names_repeat_offenders(foundry: Store) -> None:
    for index, day in enumerate(["2026-01-01", "2026-01-20", "2026-02-10"]):
        _breakdown(foundry, f"WO-R{index}", "F1", day, 480)
    foundry.conn.execute(
        "INSERT INTO downtime_events (code, asset_code, category, reason, started_at, "
        "minutes, actor, created_at) VALUES ('DT-1', 'F1', 'mechanical', 'Bearing', "
        "'2026-01-01T08:00:00+00:00', 900, 'sam', '2026-01-01T08:00:00+00:00')"
    )
    foundry.conn.execute(
        "INSERT INTO downtime_events (code, asset_code, category, reason, started_at, "
        "minutes, actor, created_at) VALUES ('DT-2', 'F1', 'electrical', 'Trip', "
        "'2026-01-02T08:00:00+00:00', 300, 'sam', '2026-01-02T08:00:00+00:00')"
    )
    foundry.conn.commit()
    report = reliability.report(foundry)
    assert report["assets"] == 1
    assert report["failures"] == 3
    assert report["repeat_offenders"] == ["F1"]
    pareto = report["downtime_pareto"]
    assert pareto[0]["category"] == "mechanical"
    assert pareto[0]["share_bp"] == 7500
    assert pareto[-1]["cumulative_bp"] == 10_000

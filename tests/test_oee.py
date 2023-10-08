"""OEE: availability nets unplanned stops, performance caps at the
ideal cycle, open downtime stays visible."""

from pathlib import Path

import pytest

from meltmark import exporting, oee, transfer
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store
from seed import ACTOR


def test_shift_oee_math(foundry: Store) -> None:
    oee.record_shift(foundry, ACTOR, "SH-1", "F1", "2027-01-05", 480, 60,
                     total_count=360, good_count=342)  # fmt: skip
    oee.record_downtime(foundry, ACTOR, "DT-1", "F1", "unplanned", "breakdown",
                        "2027-01-05T08:00:00+02:00", "2027-01-05T09:00:00+02:00")  # fmt: skip
    oee.record_downtime(foundry, ACTOR, "DT-2", "F1", "planned", "changeover",
                        "2027-01-05T12:00:00+02:00", minutes=30)  # fmt: skip
    result = oee.shift_oee(foundry, "SH-1")
    assert result["unplanned_minutes"] == 60
    assert result["planned_stop_minutes"] == 30
    assert result["run_minutes"] == 420
    assert result["availability_bp"] == 8_750
    # 360 castings at 60s ideal = 360 minutes of 420 run.
    assert result["performance_bp"] == 8_571
    assert result["quality_bp"] == 9_500
    assert result["oee_bp"] == 8_750 * 8_571 // 10_000 * 9_500 // 10_000


def test_open_downtime_lifecycle(foundry: Store) -> None:
    oee.record_downtime(foundry, ACTOR, "DT-1", "F1", "unplanned", "waiting_cores",
                        "2027-01-05T08:00:00+02:00")  # fmt: skip
    assert [e["code"] for e in oee.open_downtime(foundry)] == ["DT-1"]
    closed = oee.close_downtime(foundry, ACTOR, "DT-1", "2027-01-05T08:45:00+02:00")
    assert closed["minutes"] == 45
    with pytest.raises(ConflictError, match="already closed"):
        oee.close_downtime(foundry, ACTOR, "DT-1", "2027-01-05T09:00:00+02:00")
    with pytest.raises(ValidationError):
        oee.record_shift(foundry, ACTOR, "SH-1", "F1", "2027-01-05", 480, 60,
                         total_count=10, good_count=11)  # fmt: skip


def test_pareto_and_report(foundry: Store) -> None:
    oee.record_shift(foundry, ACTOR, "SH-1", "F1", "2027-01-05", 480, 60,
                     total_count=400, good_count=400)  # fmt: skip
    oee.record_downtime(foundry, ACTOR, "DT-1", "F1", "unplanned", "breakdown",
                        "2027-01-05T08:00:00+02:00", minutes=90)  # fmt: skip
    oee.record_downtime(foundry, ACTOR, "DT-2", "F1", "unplanned", "waiting_material",
                        "2027-01-05T10:00:00+02:00", minutes=30)  # fmt: skip
    pareto = oee.downtime_pareto(foundry, "F1")
    assert pareto[0]["reason"] == "breakdown"
    assert pareto[0]["share_bp"] == 7_500
    report = oee.oee_report(foundry, "F1")
    assert report["average_oee_bp"] == report["shifts"][0]["oee_bp"]


def test_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    oee.record_shift(foundry, ACTOR, "SH-1", "F1", "2027-01-05", 480, 60,
                     total_count=400, good_count=390)  # fmt: skip
    oee.record_downtime(foundry, ACTOR, "DT-1", "F1", "unplanned", "breakdown",
                        "2027-01-05T08:00:00+02:00", minutes=60)  # fmt: skip
    bundle = exporting.export_bundle(foundry)
    fresh = Store(tmp_path / "fresh.db")
    try:
        result = transfer.import_bundle(fresh, ACTOR, bundle)
        assert result["errors"] == []
        assert oee.shift_oee(fresh, "SH-1")["unplanned_minutes"] == 60
    finally:
        fresh.close()

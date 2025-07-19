"""Local exhaust ventilation: capture judged against design
velocity, stale readings flagged, bundle round-trip."""

from pathlib import Path

import pytest

from meltmark import lev
from meltmark.errors import ConflictError
from meltmark.store import Store
from seed import ACTOR, restored


def _hood(store: Store) -> None:
    lev.create_hood(
        store, ACTOR, "LEV-1", "Shakeout hood", "capture", 750,
        area="shakeout", duct_diameter_mm=450,
    )  # fmt: skip


def test_capture_verdict_bands() -> None:
    assert lev.capture_verdict(1000, 900) == "pass"
    assert lev.capture_verdict(1000, 899) == "watch"
    assert lev.capture_verdict(1000, 750) == "watch"
    assert lev.capture_verdict(1000, 749) == "fail"


def test_reading_judged_and_next_due_set(foundry: Store) -> None:
    _hood(foundry)
    hood = lev.record_reading(
        foundry, ACTOR, "LR-1", "LEV-1", 600, duct_pressure_pa=820, read_on="2026-09-01"
    )
    assert hood["latest_verdict"] == "watch"
    assert hood["next_reading_due_on"] == "2026-11-30"
    hood = lev.record_reading(foundry, ACTOR, "LR-2", "LEV-1", 400, read_on="2026-10-01")
    assert hood["latest_verdict"] == "fail"
    assert hood["reading_count"] == 2


def test_retired_hood_refuses_readings(foundry: Store) -> None:
    _hood(foundry)
    lev.set_hood_status(foundry, ACTOR, "LEV-1", "retired")
    with pytest.raises(ConflictError, match="readings closed"):
        lev.record_reading(foundry, ACTOR, "LR-1", "LEV-1", 700)


def test_report_flags_fail_overdue_and_unmeasured(foundry: Store) -> None:
    _hood(foundry)
    lev.create_hood(foundry, ACTOR, "LEV-2", "Fettling booth", "enclosing", 500, area="fettling")
    lev.record_reading(foundry, ACTOR, "LR-1", "LEV-1", 400, read_on="2026-09-01")
    lev.record_filter_change(
        foundry, ACTOR, "LF-1", "LEV-1", "bag", cost_cents=4200, changed_on="2026-09-02"
    )
    report = lev.lev_report(foundry, "2026-12-20")
    assert report["hoods"] == 2
    assert [entry["code"] for entry in report["failing_capture"]] == ["LEV-1"]
    assert report["overdue_readings"][0]["days_overdue"] == 20
    assert report["never_measured"] == ["LEV-2"]
    assert report["filter_cost_cents"] == 4200


def test_lev_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    _hood(foundry)
    lev.set_hood_status(foundry, ACTOR, "LEV-1", "running")
    lev.record_reading(foundry, ACTOR, "LR-1", "LEV-1", 720, read_on="2026-12-01")
    lev.record_filter_change(foundry, ACTOR, "LF-1", "LEV-1", "cartridge", cost_cents=6100)
    with restored(foundry, tmp_path) as fresh:
        hood = lev.get_hood(fresh, "LEV-1")
        assert hood["status"] == "running"
        assert hood["latest_verdict"] == "pass"
        assert hood["filter_cost_cents"] == 6100

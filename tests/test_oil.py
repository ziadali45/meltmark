"""Oil analysis: three-level verdict from recorded limits."""

from pathlib import Path

import pytest

from meltmark import oil
from meltmark.errors import ConflictError
from meltmark.store import Store
from seed import ACTOR, restored


def _sample(store: Store, code: str = "OS-1", water: int = 120, viscosity: int = 460_000) -> None:
    oil.create_sample(
        store, ACTOR, code, "GBX-1", viscosity, 414_000, 506_000, 500, 100,
        sampled_on="2027-01-01", water_ppm=water,
    )  # fmt: skip


def test_normal_verdict_within_limits(foundry: Store) -> None:
    _sample(foundry)
    oil.record_metal(foundry, ACTOR, "OM-1", "OS-1", "iron", 40)
    reported = oil.report_sample(foundry, ACTOR, "OS-1")
    assert reported["verdict"] == "normal"
    assert reported["over_limit_metals"] == []
    with pytest.raises(ConflictError, match="readings closed"):
        oil.record_metal(foundry, ACTOR, "OM-2", "OS-1", "copper", 10)


def test_caution_when_any_limit_passed(foundry: Store) -> None:
    _sample(foundry, water=600)
    oil.record_metal(foundry, ACTOR, "OM-1", "OS-1", "iron", 80)
    assert oil.report_sample(foundry, ACTOR, "OS-1")["verdict"] == "caution"
    _sample(foundry, "OS-2", viscosity=520_000)
    assert oil.report_sample(foundry, ACTOR, "OS-2")["verdict"] == "caution"


def test_critical_beyond_twice_limit_or_quarter_window(foundry: Store) -> None:
    _sample(foundry)
    oil.record_metal(foundry, ACTOR, "OM-1", "OS-1", "iron", 250)
    reported = oil.report_sample(foundry, ACTOR, "OS-1")
    assert reported["verdict"] == "critical"
    assert reported["over_limit_metals"] == ["iron"]
    _sample(foundry, "OS-2", viscosity=300_000)
    assert oil.report_sample(foundry, ACTOR, "OS-2")["verdict"] == "critical"


def test_metal_once_per_sample_and_report(foundry: Store) -> None:
    _sample(foundry)
    oil.record_metal(foundry, ACTOR, "OM-1", "OS-1", "iron", 250)
    with pytest.raises(ConflictError, match="already reports iron"):
        oil.record_metal(foundry, ACTOR, "OM-2", "OS-1", "iron", 10)
    oil.report_sample(foundry, ACTOR, "OS-1")
    report = oil.oil_report(foundry)
    assert report["critical"] == 1
    assert report["worst_metals"][0] == {"machine_code": "GBX-1", "metal": "iron", "max_ppm": 250}
    assert [s["code"] for s in oil.list_samples(foundry, machine_code="GBX-1")] == ["OS-1"]


def test_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    _sample(foundry)
    oil.record_metal(foundry, ACTOR, "OM-1", "OS-1", "iron", 40)
    oil.report_sample(foundry, ACTOR, "OS-1")
    with restored(foundry, tmp_path) as fresh:
        sample = oil.get_sample(fresh, "OS-1")
        assert sample["verdict"] == "normal"
        assert sample["metals"][0]["metal"] == "iron"

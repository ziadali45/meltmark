"""Chemistry capability against alloy element limits."""

from meltmark import chemistry_capability, lab
from meltmark.store import Store
from seed import ACTOR


def test_capability_stats(foundry: Store) -> None:
    for index, ppm in enumerate((33_000, 34_000, 35_000, 34_500)):
        lab.record_reading(
            foundry,
            ACTOR,
            f"SR-{index}",
            "H-1",
            "final",
            {"C": ppm},
            taken_at=f"2027-02-01T08:0{index}:00+00:00",
        )
    report = chemistry_capability.chemistry_capability(foundry, "GJL250")
    carbon = report["elements"][0]
    assert carbon["element"] == "C"
    assert carbon["readings"] == 4
    assert carbon["low_ppm"] == 32_000
    assert carbon["outside_limits"] == 0
    assert carbon["cpk_milli"] is not None


def test_no_readings_no_elements(foundry: Store) -> None:
    report = chemistry_capability.chemistry_capability(foundry)
    assert report == {"elements": [], "incapable": []}

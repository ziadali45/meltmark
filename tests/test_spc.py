from decimal import Decimal

import pytest

from meltmark import lab, spc, spc_import, spc_stats
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store
from seed import ACTOR, seed_accepted_lot, seed_foundry


def _series(store: Store) -> None:
    seed_foundry(store)
    spc.create_series(
        store,
        ACTOR,
        "SPC-C",
        "Carbon in GJL250",
        "chemistry",
        unit="ppm",
        alloy_code="GJL250",
        lsl_milli=3_200_000,
        usl_milli=3_600_000,
        target_milli=3_400_000,
    )


def test_series_validation_and_listing(store: Store) -> None:
    _series(store)
    assert spc.get_series(store, "SPC-C")["alloy_code"] == "GJL250"
    assert [row["code"] for row in spc.list_series(store, kind="chemistry")] == ["SPC-C"]
    assert spc.series_by_kind(store)[0]["series_kind"] == "chemistry"
    with pytest.raises(ValidationError, match="must be below upper"):
        spc.create_series(
            store, ACTOR, "SPC-X", "Bad limits", "hardness", lsl_milli=240_000, usl_milli=180_000
        )
    spc.retire_series(store, ACTOR, "SPC-C")
    with pytest.raises(ConflictError, match="already retired"):
        spc.retire_series(store, ACTOR, "SPC-C")
    with pytest.raises(ConflictError, match="is retired"):
        spc_stats.record_point(store, ACTOR, "P-1", "SPC-C", 3_400_000, "2026-12-20T08:00:00+00:00")


def test_statistics_exact_decimal_capability(store: Store) -> None:
    _series(store)
    values = [3_300_000, 3_400_000, 3_500_000, 3_400_000, 3_400_000]
    for index, value in enumerate(values):
        spc_stats.record_point(
            store, ACTOR, f"P-{index}", "SPC-C", value, f"2026-12-2{index}T08:00:00+00:00"
        )
    stats = spc_stats.series_statistics(store, "SPC-C")
    assert stats["points"] == 5
    assert stats["mean_milli"] == "3400000.0000"
    assert stats["median_milli"] == "3400000.0000"
    # Sample sigma of the five values is sqrt(5e9) milli-ppm.
    assert abs(Decimal(stats["sigma_milli"]) - Decimal("70710.6781")) < Decimal("0.001")
    assert stats["out_of_spec"] == 0
    assert Decimal(stats["cp"]) == Decimal(stats["cpk"])
    assert Decimal("0.94") < Decimal(stats["cpk"]) < Decimal("0.95")
    chart = spc_stats.control_chart(store, "SPC-C")
    assert chart["in_control"] is True
    assert Decimal(chart["ucl_milli"]) > Decimal(stats["mean_milli"])


def test_out_of_control_rules(store: Store) -> None:
    seed_foundry(store)
    spc.create_series(store, ACTOR, "SPC-H", "Hardness", "hardness", unit="HB")
    # Eight points above the eventual mean after eight below it: run rule.
    values = [190_000] * 8 + [220_000] * 8
    for index, value in enumerate(values):
        spc_stats.record_point(
            store, ACTOR, f"H-{index}", "SPC-H", value, f"2026-12-{index + 1:02d}T08:00:00+00:00"
        )
    chart = spc_stats.control_chart(store, "SPC-H")
    rules = {row["rule"] for row in chart["violations"]}
    assert "run_8" in rules
    assert chart["in_control"] is False


def test_trend_rule_and_capability_report(store: Store) -> None:
    seed_foundry(store)
    spc.create_series(
        store,
        ACTOR,
        "SPC-D",
        "Bore",
        "dimensional",
        unit="um",
        part_number="PH-100",
        lsl_milli=49_900_000,
        usl_milli=50_100_000,
    )
    for index in range(6):
        spc_stats.record_point(
            store,
            ACTOR,
            f"D-{index}",
            "SPC-D",
            49_950_000 + index * 10_000,
            f"2026-12-{index + 1:02d}T08:00:00+00:00",
        )
    chart = spc_stats.control_chart(store, "SPC-D")
    assert "trend_6" in {row["rule"] for row in chart["violations"]}
    report = spc_stats.capability_report(store, part_number="PH-100")
    assert report["series_count"] == 1
    assert report["series"][0]["series_code"] == "SPC-D"


def test_import_chemistry_points_idempotent(store: Store) -> None:
    _series(store)
    lab.record_reading(
        store,
        ACTOR,
        "SR-1",
        "H-1",
        "final",
        {"C": 3_400, "Si": 2_100},
        taken_at="2026-12-20T08:00:00+00:00",
    )
    lab.record_reading(
        store,
        ACTOR,
        "SR-2",
        "H-1",
        "preliminary",
        {"C": 3_300},
        taken_at="2026-12-20T07:00:00+00:00",
    )
    imported = spc_import.import_chemistry_points(store, ACTOR, "SPC-C", "C")
    assert imported["imported"] == 1
    assert imported["points"] == 1
    assert imported["mean_milli"] == "3400000.0000"
    again = spc_import.import_chemistry_points(store, ACTOR, "SPC-C", "c")
    assert again["imported"] == 0
    assert again["skipped_existing"] == 1
    points = spc_stats.list_points(store, "SPC-C")
    assert points[0]["source_ref"] == "H-1"


def test_import_inspection_points_idempotent(store: Store) -> None:
    seed_accepted_lot(store)
    spc.create_series(
        store,
        ACTOR,
        "SPC-H",
        "Hardness PH-100",
        "hardness",
        unit="HB",
        part_number="PH-100",
        lsl_milli=180_000,
        usl_milli=240_000,
    )
    imported = spc_import.import_inspection_points(store, ACTOR, "SPC-H", "hardness")
    assert imported["imported"] == 1
    assert imported["points"] == 1
    assert imported["mean_milli"] == "210000.0000"
    again = spc_import.import_inspection_points(store, ACTOR, "SPC-H", "hardness")
    assert again["imported"] == 0
    assert again["skipped_existing"] == 1
    points = spc_stats.list_points(store, "SPC-H")
    assert points[0]["value_milli"] == 210_000
    assert points[0]["source_ref"] == "LOT-1"
    bore = spc_import.import_inspection_points(store, ACTOR, "SPC-H", "bore")
    assert bore["imported"] == 0
    with pytest.raises(ValidationError, match="check name"):
        spc_import.import_inspection_points(store, ACTOR, "SPC-H", "  ")

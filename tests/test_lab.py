import pytest

from meltmark import lab, ladles, lots, pouring
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store
from seed import ACTOR


def test_reading_judged_against_alloy_spec(melted: Store) -> None:
    reading = lab.record_reading(
        melted, ACTOR, "SR-1", "H-1", "preliminary", {"C": 33_500, "Si": 21_000, "P": 400}
    )
    assert reading["elements"] == {"C": 33_500, "P": 400, "Si": 21_000}
    comparison = reading["comparison"]
    assert comparison["passed"] is True
    assert comparison["unspecified_measured"] == ["P", "Si"]
    low = lab.record_reading(melted, ACTOR, "SR-2", "H-1", "final", {"C": 30_000})
    assert low["comparison"]["passed"] is False
    assert low["comparison"]["results"][0]["verdict"] == "below_min"
    with pytest.raises(ValidationError, match="unknown element"):
        lab.record_reading(melted, ACTOR, "SR-3", "H-1", "final", {"Xx": 10})
    with pytest.raises(ValidationError, match="over 100%"):
        lab.record_reading(melted, ACTOR, "SR-4", "H-1", "final", {"C": 600_000, "Si": 500_000})
    assert [r["code"] for r in lab.list_readings(melted, sample_kind="final")] == ["SR-2"]


def test_correction_plan_exact_grams(melted: Store) -> None:
    lab.record_reading(melted, ACTOR, "SR-1", "H-1", "preliminary", {"C": 30_000})
    plan = lab.plan_correction(melted, "H-1", "C", grade_bp=9_000, recovery_bp=8_000)
    # 800 kg melt, 30000 -> 34000 ppm, 90% grade at 80% recovery.
    assert plan["kind"] == "addition"
    assert plan["grams"] == 4_665
    assert plan["predicted_ppm"] >= 34_000
    assert plan["cap_g"] == 40_000
    recorded = lab.record_correction(
        melted, ACTOR, "CA-1", "H-1", "C", grade_bp=9_000, recovery_bp=8_000
    )
    assert recorded["recorded"] is True
    assert recorded["grams"] == 4_665


def test_correction_cap_and_dilution(melted: Store) -> None:
    lab.record_reading(melted, ACTOR, "SR-1", "H-1", "preliminary", {"C": 1_000, "Si": 30_000})
    with pytest.raises(ConflictError, match="exceeds the correction cap"):
        lab.plan_correction(melted, "H-1", "C", grade_bp=9_000, recovery_bp=5_000)
    dilution = lab.plan_correction(melted, "H-1", "Si", grade_bp=7_500, target_bp=290)
    assert dilution["kind"] == "dilution"
    assert dilution["grams"] == 27_587
    assert dilution["predicted_ppm"] <= 29_000
    with pytest.raises(ValidationError, match="can never reach"):
        lab.plan_correction(melted, "H-1", "C", grade_bp=100, target_bp=340)
    with pytest.raises(ConflictError, match="no Mn reading"):
        lab.plan_correction(melted, "H-1", "Mn", grade_bp=7_500)


def test_release_hold_and_pour_blocking(melted: Store) -> None:
    ladles.create_ladle(melted, ACTOR, "L-1", "Ladle 1", 500_000, lining_limit=20)
    ladles.record_preheat(melted, ACTOR, "L-1", 900)
    lab.record_reading(melted, ACTOR, "SR-1", "H-1", "final", {"C": 30_000})
    status = lab.heat_lab_status(melted, "H-1")
    assert status["pour_blocked"] is True
    with pytest.raises(ConflictError, match="no release decision"):
        pouring.start_pour(melted, ACTOR, "P-1", "H-1", "L-1", temp_c=1420)
    with pytest.raises(ConflictError, match="does not pass"):
        lab.decide_heat(melted, ACTOR, "HD-1", "H-1", "released")
    held = lab.decide_heat(melted, ACTOR, "HD-2", "H-1", "held", reason="carbon low")
    assert held["pour_blocked"] is True
    with pytest.raises(ConflictError, match="held by the lab: carbon low"):
        pouring.start_pour(melted, ACTOR, "P-1", "H-1", "L-1", temp_c=1420)
    lab.record_reading(melted, ACTOR, "SR-2", "H-1", "final", {"C": 34_000})
    released = lab.decide_heat(melted, ACTOR, "HD-3", "H-1", "released")
    assert released["pour_blocked"] is False
    pour = pouring.start_pour(melted, ACTOR, "P-1", "H-1", "L-1", temp_c=1420)
    assert pour["status"] == "open"


def test_reading_guards_and_verdicts(melted: Store) -> None:
    with pytest.raises(ValidationError, match="at least one element"):
        lab.record_reading(melted, ACTOR, "SR-0", "H-1", "final", {})
    with pytest.raises(ValidationError, match=r"0\.\.1000000 ppm"):
        lab.record_reading(melted, ACTOR, "SR-0", "H-1", "final", {"C": -5})
    missing = lab.record_reading(melted, ACTOR, "SR-1", "H-1", "final", {"Si": 21_000})
    assert missing["comparison"]["results"][0]["verdict"] == "missing"
    assert missing["comparison"]["passed"] is False
    high = lab.record_reading(melted, ACTOR, "SR-2", "H-1", "final", {"C": 40_000})
    assert high["comparison"]["results"][0]["verdict"] == "above_max"


def test_correction_guards(melted: Store) -> None:
    lab.record_reading(melted, ACTOR, "SR-1", "H-1", "preliminary", {"C": 34_000, "Si": 21_000})
    with pytest.raises(ValidationError, match="ferroalloy grade"):
        lab.plan_correction(melted, "H-1", "C", grade_bp=0)
    with pytest.raises(ValidationError, match="recovery must be"):
        lab.plan_correction(melted, "H-1", "C", grade_bp=9_000, recovery_bp=0)
    with pytest.raises(ValidationError, match="no Si specification"):
        lab.plan_correction(melted, "H-1", "Si", grade_bp=7_500)
    with pytest.raises(ValidationError, match="target must be"):
        lab.plan_correction(melted, "H-1", "C", grade_bp=9_000, target_bp=0)
    at_target = lab.plan_correction(melted, "H-1", "C", grade_bp=9_000)
    assert at_target["kind"] == "none"
    assert at_target["grams"] == 0
    with pytest.raises(ConflictError, match="not a correction addition"):
        lab.record_correction(melted, ACTOR, "CA-1", "H-1", "C", grade_bp=9_000)


def test_decision_guards(melted: Store) -> None:
    with pytest.raises(ConflictError, match="no final reading"):
        lab.decide_heat(melted, ACTOR, "HD-1", "H-1", "released")
    lab.record_reading(melted, ACTOR, "SR-1", "H-1", "final", {"C": 34_000})
    with pytest.raises(ValidationError, match="holding a heat needs a reason"):
        lab.decide_heat(melted, ACTOR, "HD-2", "H-1", "held")


def test_certificate_of_analysis(poured: Store) -> None:
    cert = lab.certificate_of_analysis(poured, "H-1")
    assert cert["alloy_code"] == "GJL250"
    assert cert["final_reading"] is None
    assert cert["specification"][0]["element"] == "C"
    lots.shakeout_lot(poured, ACTOR, "LOT-1", "M-1", 4)
    lot_cert = lab.lot_certificate(poured, "LOT-1")
    assert lot_cert["lot_code"] == "LOT-1"
    assert lot_cert["heat_code"] == "H-1"
    assert [row["lot_code"] for row in lot_cert["lots"]] == ["LOT-1"]

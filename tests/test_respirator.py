"""Respirator fit testing: the harmonic overall factor and the
facepiece requirement decide pass or fail, with annual retest."""

from pathlib import Path

import pytest

from meltmark import respirator, specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store
from seed import ACTOR, restored


def _test(store: Store, code: str = "FIT-1", method: str = "quantitative") -> None:
    respirator.create_fit_test(
        store,
        ACTOR,
        code,
        "op-7",
        "MaskPro 2000",
        method=method,
        area="shakeout bay",
        mask_size="M",
        tested_on="2027-01-01",
    )


def _exercises(store: Store, factors: list[int]) -> None:
    for index, (exercise, factor) in enumerate(zip(specs.FIT_EXERCISES, factors, strict=False)):
        respirator.record_exercise(
            store, ACTOR, f"FE-{index}", "FIT-1", exercise, fit_factor=factor
        )


def test_fit_overall_is_harmonic_mean(foundry: Store) -> None:
    _test(foundry)
    _exercises(foundry, [200, 200, 200, 50])
    reported = respirator.report_fit_test(foundry, ACTOR, "FIT-1")
    # Harmonic mean of 200,200,200,50 is 114, not the 162 average.
    assert reported["overall_factor"] == 114
    assert reported["verdict"] == "pass"
    assert reported["next_due_on"] == "2028-01-01"


def test_fit_one_leaking_exercise_fails(foundry: Store) -> None:
    _test(foundry)
    _exercises(foundry, [500, 500, 500, 20])
    reported = respirator.report_fit_test(foundry, ACTOR, "FIT-1")
    assert reported["overall_factor"] == 71
    assert reported["verdict"] == "fail"
    assert reported["next_due_on"] is None


def test_fit_qualitative_needs_pass_or_fail(foundry: Store) -> None:
    _test(foundry, method="qualitative")
    with pytest.raises(ValidationError, match="pass or fail"):
        respirator.record_exercise(foundry, ACTOR, "FE-0", "FIT-1", "talking", fit_factor=200)
    for index, exercise in enumerate(specs.FIT_EXERCISES[:4]):
        respirator.record_exercise(
            foundry, ACTOR, f"FE-{index + 1}", "FIT-1", exercise, result="pass"
        )
    reported = respirator.report_fit_test(foundry, ACTOR, "FIT-1")
    assert reported["verdict"] == "pass"
    assert reported["overall_factor"] is None


def test_fit_report_needs_four_exercises_once_each(foundry: Store) -> None:
    _test(foundry)
    respirator.record_exercise(foundry, ACTOR, "FE-0", "FIT-1", "talking", fit_factor=300)
    with pytest.raises(ConflictError, match="already records talking"):
        respirator.record_exercise(foundry, ACTOR, "FE-1", "FIT-1", "talking", fit_factor=300)
    with pytest.raises(ConflictError, match="at least four"):
        respirator.report_fit_test(foundry, ACTOR, "FIT-1")
    assert respirator.required_factor("full_face") == 500


def test_fit_report_lists_overdue_retests(foundry: Store) -> None:
    _test(foundry)
    _exercises(foundry, [200, 200, 200, 200])
    respirator.report_fit_test(foundry, ACTOR, "FIT-1")
    report = respirator.respirator_report(foundry, as_of="2028-02-01")
    assert report["passed"] == 1
    assert report["by_model"][0]["mask_model"] == "MaskPro 2000"
    assert [row["worker"] for row in report["overdue"]] == ["op-7"]
    assert [t["code"] for t in respirator.list_fit_tests(foundry, worker="op-7")] == ["FIT-1"]


def test_fit_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    _test(foundry)
    _exercises(foundry, [200, 200, 200, 200])
    respirator.report_fit_test(foundry, ACTOR, "FIT-1")
    with restored(foundry, tmp_path) as fresh:
        test = respirator.get_fit_test(fresh, "FIT-1")
        assert test["overall_factor"] == 200
        assert test["verdict"] == "pass"
        assert test["exercise_count"] == 4

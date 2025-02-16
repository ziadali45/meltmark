"""Respirator fit testing: one test per worker and facepiece,
built from the standard exercise protocol.

Quantitative exercises record a fit factor each; the overall
factor is their harmonic mean, so one leaking exercise drags the
result down instead of being averaged away. Qualitative exercises
record pass or fail. The required factor follows the facepiece:
100 for a half mask, 500 for full-face and powered units."""

from datetime import timedelta
from typing import Any

from meltmark import specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Rows, Store
from meltmark.units import as_of_date, clean_code, clean_text, date_or_today, parse_date

_REQUIRED_FACTORS = {"half_mask": 100, "full_face": 500, "powered": 500}


def required_factor(kind: str) -> int:
    """The overall fit factor a facepiece kind must reach."""
    return _REQUIRED_FACTORS[kind]


def create_fit_test(
    store: Store,
    actor: str | None,
    code: str,
    worker: str,
    mask_model: str,
    kind: str = "half_mask",
    method: str = "quantitative",
    area: str = "",
    mask_size: str = "",
    tested_on: str | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """Open a fit test for one worker and facepiece."""
    cleaned = clean_code(code, "fit test code")
    person = clean_text(worker, "worker")
    model = clean_text(mask_model, "mask model")
    chosen_kind = specs.check_member(kind, specs.RESPIRATOR_KINDS, "kind")
    chosen_method = specs.check_member(method, specs.FIT_METHODS, "method")
    day = date_or_today(tested_on, "tested on")
    store.insert_audited(
        actor,
        "respirator_fit_test",
        cleaned,
        f"worker={person} model={model} kind={chosen_kind}",
        "respirator_fit_tests",
        {
            "code": cleaned,
            "worker": person,
            "area": area.strip(),
            "mask_model": model,
            "mask_size": mask_size.strip(),
            "kind": chosen_kind,
            "method": chosen_method,
            "tested_on": day,
            "required_factor": required_factor(chosen_kind),
            "notes": notes.strip(),
        },
        "respirator fit test",
    )
    return get_fit_test(store, cleaned)


def _with_overall(store: Store, rows: Rows) -> Rows:
    store.attach_children(rows, "respirator_fit_exercises", "test_id", "exercises", "exercise")
    for row in rows:
        exercises = row["exercises"]
        factors = [int(e["fit_factor"]) for e in exercises if e["fit_factor"] is not None]
        row["exercise_count"] = len(exercises)
        row["derived_overall_factor"] = (
            round(len(factors) / sum(1.0 / factor for factor in factors)) if factors else None
        )
        row["failed_exercises"] = [e["exercise"] for e in exercises if e["result"] == "fail"]
    return rows


def get_fit_test(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(
        "SELECT * FROM respirator_fit_tests WHERE code = ?",
        code,
        "respirator fit test",
        "fit test code",
    )
    return _with_overall(store, [row])[0]


def list_fit_tests(
    store: Store,
    worker: str | None = None,
    kind: str | None = None,
    status: str | None = None,
) -> Rows:
    rows = store.filtered(
        "SELECT * FROM respirator_fit_tests",
        [
            ("worker = ?", worker.strip() if worker else None),
            specs.member_filter("kind = ?", kind, specs.RESPIRATOR_KINDS, "kind"),
            specs.member_filter("status = ?", status, specs.FIT_STATUSES, "status"),
        ],
        "tested_on DESC, code",
    )
    return _with_overall(store, rows)


def record_exercise(
    store: Store,
    actor: str | None,
    code: str,
    test_code: str,
    exercise: str,
    fit_factor: int | None = None,
    result: str = "",
) -> dict[str, Any]:
    """Record one protocol exercise on an open fit test. A
    quantitative test needs a factor per exercise; a qualitative
    test needs a pass or fail instead, never both shapes mixed."""
    cleaned = clean_code(code, "exercise code")
    chosen = specs.check_member(exercise, specs.FIT_EXERCISES, "exercise")
    with store.audited(actor, "record_exercise", "respirator_fit_test", test_code) as entry:
        test = get_fit_test(store, test_code)
        entry.code = test["code"]
        if test["status"] != "open":
            raise ConflictError(f"fit test {test['code']} is reported; exercises are closed")
        if any(e["exercise"] == chosen for e in test["exercises"]):
            raise ConflictError(f"fit test {test['code']} already records {chosen}")
        if test["method"] == "quantitative":
            if fit_factor is None or fit_factor <= 0:
                raise ValidationError("quantitative exercise needs a positive fit factor")
            recorded_result = ""
        else:
            if result not in ("pass", "fail"):
                raise ValidationError(f"qualitative result must be pass or fail, got {result!r}")
            fit_factor = None
            recorded_result = result
        entry.detail = f"exercise={chosen} factor={fit_factor} result={recorded_result}"
        store.insert_audited_row(
            entry,
            "respirator_fit_exercises",
            {
                "code": cleaned,
                "test_id": test["id"],
                "exercise": chosen,
                "fit_factor": fit_factor,
                "result": recorded_result,
            },
            "respirator fit exercise",
            cleaned,
        )
    return get_fit_test(store, test_code)


def report_fit_test(store: Store, actor: str | None, code: str) -> dict[str, Any]:
    """Report a fit test once at least four exercises are recorded.
    A pass sets the next annual due date from the test date."""
    with store.audited(actor, "report", "respirator_fit_test", code) as entry:
        test = get_fit_test(store, code)
        entry.code = test["code"]
        if test["status"] != "open":
            raise ConflictError(f"fit test {test['code']} is already reported")
        if int(test["exercise_count"]) < 4:
            raise ConflictError(
                f"fit test {test['code']} has {test['exercise_count']} exercises; "
                "at least four required"
            )
        overall = test["derived_overall_factor"]
        if test["method"] == "quantitative":
            passed = overall is not None and overall >= int(test["required_factor"])
            verdict = "pass" if passed else "fail"
        else:
            verdict = "fail" if test["failed_exercises"] else "pass"
        due = None
        if verdict == "pass":
            due = (parse_date(test["tested_on"], "tested on") + timedelta(days=365)).isoformat()
        entry.detail = f"overall={overall} verdict={verdict} next_due={due}"
        store.conn.execute(
            "UPDATE respirator_fit_tests SET status = 'reported', "
            "overall_factor = ?, verdict = ?, next_due_on = ? WHERE id = ?",
            (overall, verdict, due, test["id"]),
        )
    return get_fit_test(store, code)


def respirator_report(store: Store, as_of: str | None = None) -> dict[str, Any]:
    """Reported fit tests by mask model with pass counts, plus the
    workers whose annual retest is overdue at the as-of date."""
    day = as_of_date(as_of)
    totals = store.aggregate(
        "SELECT COUNT(*) AS tests, SUM(status = 'reported') AS reported, "
        "SUM(verdict = 'pass') AS passed, SUM(verdict = 'fail') AS failed "
        "FROM respirator_fit_tests"
    )
    by_model = store.rows(
        "SELECT mask_model, COUNT(*) AS tests, SUM(verdict = 'pass') AS passed "
        "FROM respirator_fit_tests WHERE status = 'reported' "
        "GROUP BY mask_model ORDER BY passed, mask_model"
    )
    overdue = store.rows(
        "SELECT code, worker, mask_model, next_due_on FROM respirator_fit_tests "
        "WHERE verdict = 'pass' AND next_due_on < ? ORDER BY next_due_on, code",
        (day.isoformat(),),
    )
    return {
        "as_of": day.isoformat(),
        "tests": int(totals["tests"]),
        "reported": int(totals["reported"] or 0),
        "passed": int(totals["passed"] or 0),
        "failed": int(totals["failed"] or 0),
        "by_model": by_model,
        "overdue": overdue,
    }

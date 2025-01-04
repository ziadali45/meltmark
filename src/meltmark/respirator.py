"""Respirator fit testing: one test per worker and facepiece,
built from the standard exercise protocol.

Quantitative exercises record a fit factor each; the overall
factor is their harmonic mean, so one leaking exercise drags the
result down instead of being averaged away. Qualitative exercises
record pass or fail. The required factor follows the facepiece:
100 for a half mask, 500 for full-face and powered units."""

from typing import Any

from meltmark import specs
from meltmark.store import Rows, Store
from meltmark.units import clean_code, clean_text, date_or_today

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

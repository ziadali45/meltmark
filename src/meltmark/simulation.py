"""Casting simulation: predicted shrinkage and porosity per part,
findings dispositioned before approval, and poured actuals
compared with the prediction.

A run is a model, not a result: it starts as a draft, its
findings carry the defect locations the model flagged, and only
a run whose findings are all dispositioned can be approved for
tooling. When castings are poured, the measured porosity is
recorded against the prediction so model error is a measured
quantity per alloy rather than an opinion about the software."""

from typing import Any

from meltmark import specs
from meltmark.errors import ValidationError
from meltmark.store import Rows, Store
from meltmark.units import clean_code, clean_part_number, date_or_today, require_positive

# Prediction error bands in basis points of porosity: within
# 0.25% the model is accurate, within 1% it is watch, beyond
# that the model missed the casting it claimed to predict.
_ACCURATE_BP = 25
_WATCH_BP = 100


def prediction_verdict(error_bp: int) -> str:
    """Accuracy band for one predicted-vs-actual porosity error."""
    if error_bp <= _ACCURATE_BP:
        return "accurate"
    if error_bp <= _WATCH_BP:
        return "watch"
    return "inaccurate"


def create_run(
    store: Store,
    actor: str | None,
    code: str,
    part_number: str,
    alloy_code: str,
    pouring_temp_c: int,
    mould_temp_c: int,
    predicted_shrinkage_bp: int,
    predicted_porosity_bp: int,
    software: str = "",
    mesh_elements: int = 0,
    run_on: str | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """Record one simulation run in draft, with the process
    window it assumed stated on the record."""
    cleaned = clean_code(code, "simulation code")
    require_positive(pouring_temp_c, "pouring temperature")
    require_positive(mould_temp_c, "mould temperature")
    if predicted_shrinkage_bp < 0 or predicted_porosity_bp < 0:
        raise ValidationError("predicted shrinkage and porosity must not be negative")
    if mesh_elements < 0:
        raise ValidationError("mesh elements must not be negative")
    day = date_or_today(run_on, "run on")
    store.insert_audited(
        actor,
        "simulation_run",
        cleaned,
        f"part={part_number.strip()} porosity_bp={predicted_porosity_bp}",
        "simulation_runs",
        {
            "code": cleaned,
            "part_number": clean_part_number(part_number),
            "alloy_code": clean_code(alloy_code, "alloy code"),
            "software": software.strip(),
            "mesh_elements": mesh_elements,
            "pouring_temp_c": pouring_temp_c,
            "mould_temp_c": mould_temp_c,
            "predicted_shrinkage_bp": predicted_shrinkage_bp,
            "predicted_porosity_bp": predicted_porosity_bp,
            "status": "draft",
            "run_on": day,
            "notes": notes.strip(),
        },
        "simulation run",
    )
    return get_run(store, cleaned)


def _decorate(store: Store, rows: Rows) -> Rows:
    store.attach_children(rows, "simulation_findings", "run_id", "findings", "code")
    store.attach_children(rows, "simulation_actuals", "run_id", "actuals", "compared_on, code")
    for row in rows:
        row["open_findings"] = [
            finding["code"] for finding in row["findings"] if finding["disposition"] == "open"
        ]
        errors = [int(actual["porosity_error_bp"]) for actual in row["actuals"]]
        row["mean_porosity_error_bp"] = sum(errors) // len(errors) if errors else None
    return rows


def get_run(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(
        "SELECT * FROM simulation_runs WHERE code = ?",
        code,
        "simulation run",
        "simulation code",
    )
    return _decorate(store, [row])[0]


def list_runs(
    store: Store,
    part_number: str | None = None,
    status: str | None = None,
) -> Rows:
    rows = store.filtered(
        "SELECT * FROM simulation_runs",
        [
            ("part_number = ?", part_number.strip() if part_number else None),
            specs.member_filter("status = ?", status, specs.SIMULATION_STATUSES, "status"),
        ],
        "run_on, code",
    )
    return _decorate(store, rows)

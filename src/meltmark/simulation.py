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
from meltmark.errors import ConflictError, ValidationError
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


def add_finding(
    store: Store,
    actor: str | None,
    code: str,
    run_code: str,
    kind: str,
    severity_bp: int,
    location: str = "",
    notes: str = "",
) -> dict[str, Any]:
    """Flag one predicted defect location on a draft run."""
    cleaned = clean_code(code, "finding code")
    chosen = specs.check_member(kind, specs.SIMULATION_FINDING_KINDS, "finding kind")
    if severity_bp < 0:
        raise ValidationError("finding severity must not be negative")
    with store.audited(actor, "simulation_finding", "simulation_run", run_code) as entry:
        run = get_run(store, run_code)
        entry.code = run["code"]
        if run["status"] in ("approved", "rejected"):
            raise ConflictError(f"simulation {run['code']} is {run['status']}; findings closed")
        entry.detail = f"finding={cleaned} kind={chosen} severity_bp={severity_bp}"
        store.insert_audited_row(
            entry,
            "simulation_findings",
            {
                "code": cleaned,
                "run_id": run["id"],
                "kind": chosen,
                "location": location.strip(),
                "severity_bp": severity_bp,
                "disposition": "open",
                "notes": notes.strip(),
            },
            "simulation finding",
            cleaned,
        )
    return get_run(store, run_code)


def disposition_finding(
    store: Store,
    actor: str | None,
    finding_code: str,
    disposition: str,
) -> dict[str, Any]:
    """Accept or mitigate one finding; the run it belongs to is
    returned with its remaining open findings."""
    chosen = specs.check_member(disposition, specs.SIMULATION_DISPOSITIONS, "disposition")
    if chosen == "open":
        raise ValidationError("disposition must accept or mitigate the finding")
    with store.audited(actor, "simulation_disposition", "simulation_finding", finding_code) as e:
        finding = store.by_code(
            "SELECT f.*, r.code AS run_code FROM simulation_findings f "
            "JOIN simulation_runs r ON r.id = f.run_id WHERE f.code = ?",
            finding_code,
            "simulation finding",
            "finding code",
        )
        e.code = finding["code"]
        e.detail = f"disposition {finding['disposition']} -> {chosen}"
        store.conn.execute(
            "UPDATE simulation_findings SET disposition = ? WHERE id = ?",
            (chosen, finding["id"]),
        )
    return get_run(store, str(finding["run_code"]))


def decide_run(
    store: Store,
    actor: str | None,
    code: str,
    decision: str,
) -> dict[str, Any]:
    """Complete, approve or reject a run. Approval is the tooling
    gate: every finding must be dispositioned first."""
    chosen = specs.check_member(decision, specs.SIMULATION_STATUSES, "decision")
    if chosen == "draft":
        raise ValidationError("decision must complete, approve or reject the run")
    with store.audited(actor, "simulation_decision", "simulation_run", code) as entry:
        run = get_run(store, code)
        entry.code = run["code"]
        if run["status"] in ("approved", "rejected"):
            raise ConflictError(f"simulation {run['code']} is {run['status']}; decision final")
        if chosen == "approved" and run["open_findings"]:
            raise ConflictError(
                f"simulation {run['code']} has open findings: {', '.join(run['open_findings'])}"
            )
        entry.detail = f"status {run['status']} -> {chosen}"
        store.conn.execute(
            "UPDATE simulation_runs SET status = ? WHERE id = ?", (chosen, run["id"])
        )
    return get_run(store, code)


def record_actual(
    store: Store,
    actor: str | None,
    code: str,
    run_code: str,
    quantity: int,
    actual_porosity_bp: int,
    lot_code: str = "",
    scrap_quantity: int = 0,
    compared_on: str | None = None,
) -> dict[str, Any]:
    """Compare poured castings with the prediction: porosity
    error and its accuracy verdict derive from the two rates."""
    cleaned = clean_code(code, "actual code")
    require_positive(quantity, "quantity")
    if actual_porosity_bp < 0:
        raise ValidationError("actual porosity must not be negative")
    if scrap_quantity < 0 or scrap_quantity > quantity:
        raise ValidationError("scrap quantity must lie between zero and quantity")
    day = date_or_today(compared_on, "compared on")
    with store.audited(actor, "simulation_actual", "simulation_run", run_code) as entry:
        run = get_run(store, run_code)
        entry.code = run["code"]
        error = abs(actual_porosity_bp - int(run["predicted_porosity_bp"]))
        verdict = prediction_verdict(error)
        entry.detail = f"actual={cleaned} error_bp={error} verdict={verdict}"
        store.insert_audited_row(
            entry,
            "simulation_actuals",
            {
                "code": cleaned,
                "run_id": run["id"],
                "lot_code": lot_code.strip().upper(),
                "quantity": quantity,
                "scrap_quantity": scrap_quantity,
                "actual_porosity_bp": actual_porosity_bp,
                "porosity_error_bp": error,
                "verdict": verdict,
                "compared_on": day,
            },
            "simulation actual",
            cleaned,
        )
    return get_run(store, run_code)


def simulation_report(store: Store) -> dict[str, Any]:
    """Model accuracy by alloy and the approval backlog: runs
    still carrying open findings, worst prediction error first."""
    runs = list_runs(store)
    by_alloy: dict[str, dict[str, Any]] = {}
    for run in runs:
        bucket = by_alloy.setdefault(
            str(run["alloy_code"]),
            {"alloy_code": run["alloy_code"], "runs": 0, "actuals": 0, "error_bp_total": 0},
        )
        bucket["runs"] += 1
        for actual in run["actuals"]:
            bucket["actuals"] += 1
            bucket["error_bp_total"] += int(actual["porosity_error_bp"])
    alloys = []
    for bucket in by_alloy.values():
        actuals = int(bucket["actuals"])
        alloys.append(
            {
                "alloy_code": bucket["alloy_code"],
                "runs": bucket["runs"],
                "actuals": actuals,
                "mean_porosity_error_bp": (
                    int(bucket["error_bp_total"]) // actuals if actuals else None
                ),
            }
        )
    alloys.sort(key=lambda row: str(row["alloy_code"]))
    blocked = [
        {"code": run["code"], "part_number": run["part_number"], "open": run["open_findings"]}
        for run in runs
        if run["open_findings"] and run["status"] not in ("approved", "rejected")
    ]
    return {
        "runs": len(runs),
        "approved": sum(1 for run in runs if run["status"] == "approved"),
        "blocked_by_open_findings": blocked,
        "accuracy_by_alloy": alloys,
    }

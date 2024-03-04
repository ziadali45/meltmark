"""Layered audit effectiveness: do corrections stick, and which
layers actually find problems?

A correction is effective when the same question passes at its next
judged check. Repeat failures — the same question nonconforming at
consecutive checks — mean the correction treated the symptom. Layer
detection shows whether upper layers find anything the operator
layer missed, or merely re-sign conforming work.
"""

from itertools import pairwise
from typing import Any

from meltmark import specs
from meltmark.store import Store
from meltmark.units import as_of_date


def _judged_items(store: Store) -> list[dict[str, Any]]:
    return store.rows(
        "SELECT i.question, i.result, c.layer, c.area, c.auditor, c.checked_on, c.code "
        "FROM lpa_items i JOIN lpa_checks c ON c.id = i.check_id "
        "WHERE i.result != 'not_applicable' "
        "ORDER BY i.question, c.checked_on, c.code, i.code"
    )


def correction_effectiveness(store: Store) -> dict[str, Any]:
    """For each question, walk its judged history: a nonconforming
    result followed by conforming is an effective correction; followed
    by nonconforming again is a repeat failure."""
    by_question: dict[str, list[dict[str, Any]]] = {}
    for item in _judged_items(store):
        by_question.setdefault(str(item["question"]), []).append(item)
    questions = []
    effective = repeats = unresolved = 0
    for question in sorted(by_question):
        history = by_question[question]
        failures = sum(1 for item in history if item["result"] == "nonconforming")
        if not failures:
            continue
        q_effective = q_repeats = 0
        for previous, current in pairwise(history):
            if previous["result"] != "nonconforming":
                continue
            if current["result"] == "conforming":
                q_effective += 1
            else:
                q_repeats += 1
        last = history[-1]
        q_unresolved = 1 if last["result"] == "nonconforming" else 0
        effective += q_effective
        repeats += q_repeats
        unresolved += q_unresolved
        questions.append(
            {
                "question": question,
                "judged": len(history),
                "failures": failures,
                "effective_corrections": q_effective,
                "repeat_failures": q_repeats,
                "currently_failing": bool(q_unresolved),
                "last_checked_on": last["checked_on"],
                "last_result": last["result"],
            }
        )
    judged_corrections = effective + repeats
    return {
        "questions_with_failures": len(questions),
        "effective_corrections": effective,
        "repeat_failures": repeats,
        "currently_failing": unresolved,
        "effectiveness_bp": (
            effective * 10_000 // judged_corrections if judged_corrections else None
        ),
        "questions": questions,
    }


def layer_detection(store: Store, as_of: str | None = None) -> dict[str, Any]:
    """Findings by layer and area: a layer that never finds anything
    is either auditing a perfect process or not looking."""
    day = as_of_date(as_of)
    rows = store.rows(
        "SELECT c.layer, COUNT(DISTINCT c.id) AS checks, COUNT(i.id) AS judged_items, "
        "SUM(CASE WHEN i.result = 'nonconforming' THEN 1 ELSE 0 END) AS findings "
        "FROM lpa_checks c LEFT JOIN lpa_items i ON i.check_id = c.id "
        "AND i.result != 'not_applicable' GROUP BY c.layer"
    )
    by_layer = {str(row["layer"]): row for row in rows}
    layers = []
    for layer in specs.LPA_LAYERS:
        row = by_layer.get(layer, {"checks": 0, "judged_items": 0, "findings": 0})
        judged = int(row["judged_items"] or 0)
        findings = int(row["findings"] or 0)
        layers.append(
            {
                "layer": layer,
                "checks": int(row["checks"]),
                "judged_items": judged,
                "findings": findings,
                "finding_rate_bp": findings * 10_000 // judged if judged else None,
            }
        )
    areas = store.rows(
        "SELECT c.area, COUNT(i.id) AS judged_items, "
        "SUM(CASE WHEN i.result = 'nonconforming' THEN 1 ELSE 0 END) AS findings "
        "FROM lpa_checks c JOIN lpa_items i ON i.check_id = c.id "
        "WHERE i.result != 'not_applicable' GROUP BY c.area "
        "ORDER BY findings DESC, c.area"
    )
    for area in areas:
        judged = int(area["judged_items"])
        area["finding_rate_bp"] = int(area["findings"]) * 10_000 // judged if judged else None
    return {
        "as_of": day.isoformat(),
        "layers": layers,
        "silent_layers": [row["layer"] for row in layers if row["checks"] and not row["findings"]],
        "areas": areas,
    }

"""Management review: one dated roll-up of the quality system —
engineering changes, calibration, supplier quality, training,
document control, warehouse, FMEA, recall drills, packaging and
environment — each section naming its source report.

It aggregates; it never recomputes a rule another module owns. Every
signal is a count of recorded rows needing a decision, and the
review lists them by area so actions can be assigned from it."""

from typing import Any

from meltmark import (
    calibration,
    complaints,
    documents,
    engineering,
    environment,
    fmea,
    internal_audit,
    lpa,
    msa,
    packaging,
    ppap,
    recall,
    supplier_quality,
    training,
    warehouse,
)
from meltmark.store import Store
from meltmark.units import as_of_date


def _signal(area: str, name: str, items: list[Any]) -> dict[str, Any]:
    return {"area": area, "signal": name, "count": len(items), "items": items}


def management_review(store: Store, as_of: str | None = None) -> dict[str, Any]:
    """The quality-system decision list for one date."""
    day = as_of_date(as_of)
    stamp = day.isoformat()
    cal = calibration.calibration_report(store, stamp)
    matrix = training.competency_matrix(store, stamp)
    plan = training.training_plan(store, stamp)
    docs = documents.document_report(store, stamp)
    supplier = supplier_quality.supplier_quality_report(store, stamp)
    eng = engineering.engineering_report(store, stamp)
    wh = warehouse.warehouse_report(store, stamp)
    fmea_rep = fmea.fmea_report(store, stamp)
    drills = recall.recall_report(store)
    pack = packaging.packaging_report(store)
    month_start = day.replace(day=1).isoformat()
    env = environment.environmental_report(store, month_start, stamp)
    audits = internal_audit.audit_report(store, stamp)
    studies = msa.msa_report(store)
    submissions = ppap.ppap_report(store, stamp)
    complaint_rep = complaints.complaint_report(store, stamp)
    layered = lpa.lpa_report(store, stamp)
    signals = [
        _signal("calibration", "overdue_instruments", cal["overdue"]),
        _signal("calibration", "never_calibrated", cal["never_calibrated"]),
        _signal("calibration", "quarantined_instruments", cal["quarantined"]),
        _signal("training", "operations_without_cover", matrix["operations_without_cover"]),
        _signal("training", "training_due", [row["employee_code"] for row in plan["due"]]),
        _signal("documents", "review_overdue", docs["review_overdue"]),
        _signal("documents", "numbers_without_current", docs["numbers_without_current"]),
        _signal("supplier_quality", "audits_overdue", supplier["audits_overdue"]),
        _signal(
            "supplier_quality",
            "corrective_actions_overdue",
            supplier["corrective_actions_overdue"],
        ),
        _signal("supplier_quality", "suspended_or_expired", supplier["suspended_or_expired"]),
        _signal(
            "engineering",
            "stale_revision_orders",
            [row["order_code"] for row in eng["stale_revision_orders"]],
        ),
        _signal("engineering", "open_changes", [row["code"] for row in eng["open_changes"]]),
        _signal(
            "warehouse",
            "quarantined_units",
            [wh["quarantined_units"]] if wh["quarantined_units"] else [],
        ),
        _signal("warehouse", "bins_near_full", wh["bins_near_full"]),
        _signal("fmea", "open_high_priority", fmea_rep["open_high_priority"]),
        _signal("fmea", "overdue_actions", fmea_rep["overdue_actions"]),
        _signal("recall", "failed_drills", drills["failed"]),
        _signal("recall", "open_drills", drills["open"]),
        _signal("packaging", "label_mismatched", pack["label_mismatched"]),
        _signal("environment", "targets_breached", env["targets_breached"]),
        _signal("internal_audit", "overdue_actions", audits["overdue_actions"]),
        _signal("internal_audit", "areas_not_covered", audits["areas_not_covered"]),
        _signal("msa", "instruments_unacceptable", studies["instruments_unacceptable"]),
        _signal("ppap", "interim_expired", submissions["interim_expired"]),
        _signal("ppap", "interim_expiring_soon", submissions["interim_expiring_soon"]),
        _signal("complaints", "critical_open", complaint_rep["critical_open"]),
        _signal("complaints", "response_overdue", complaint_rep["response_overdue"]),
        _signal("lpa", "layers_without_recent_check", layered["layers_without_recent_check"]),
        _signal("lpa", "repeat_failures", layered["repeat_failures"]),
    ]
    active = [signal for signal in signals if signal["count"]]
    return {
        "as_of": stamp,
        "signals": signals,
        "active_signals": active,
        "signal_total": sum(signal["count"] for signal in signals),
        "areas_needing_action": sorted({signal["area"] for signal in active}),
        "sources": [
            "calibration report",
            "training matrix",
            "document report",
            "supplier-quality report",
            "engineering report",
            "warehouse report",
            "fmea report",
            "recall report",
            "packaging report",
            "environment report",
            "internal audit report",
            "msa report",
            "ppap report",
            "complaint report",
            "layered audit report",
        ],
    }

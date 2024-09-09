"""Bundle import for sand, lab, crew, safety and returns sections.

Recorded state is restored by business code without re-applying effects:
sand stock already reflects its events and consumption, labour cost
already reflects overtime, and a return's credit note is restored as the
credit_notes section recorded it, then linked here."""

from typing import Any

from meltmark import specs
from meltmark.bundle_rows import ACTOR_FIELD as _ACTOR
from meltmark.bundle_rows import CODE_FIELD as _CODE
from meltmark.bundle_rows import HEAT_FIELD as _HEAT
from meltmark.bundle_rows import NOTES_FIELD as _NOTES
from meltmark.bundle_rows import OPT_HEAT_FIELD as _OPT_HEAT
from meltmark.bundle_rows import (
    Handler,
    insert_recorded,
    nested,
    recorded_section,
    resolve,
    row,
)
from meltmark.bundle_rows import integer as _int
from meltmark.bundle_rows import member as _member
from meltmark.bundle_rows import opt_int as _opt_int
from meltmark.bundle_rows import opt_text as _opt_text
from meltmark.bundle_rows import text as _text
from meltmark.errors import NotFoundError
from meltmark.store import Store, utc_now

DEPTH_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "sand_batches",
        "sand_batch",
        (
            _CODE,
            ("name", "text"),
            ("kind", "member", specs.SAND_KINDS, None),
            ("status", "member", specs.SAND_BATCH_STATUSES, "active"),
            ("stock_g", "int0"),
            ("cost_cents_per_kg", "int0"),
            ("moisture_min_bp", "int"),
            ("moisture_max_bp", "int"),
            ("permeability_min", "int"),
            ("permeability_max", "int"),
            ("green_strength_min_dkpa", "int"),
            ("green_strength_max_dkpa", "int"),
            ("clay_min_bp", "int"),
            ("clay_max_bp", "int"),
        ),
    ),
    recorded_section(
        "sand_tests",
        "sand_test",
        (
            _CODE,
            ("batch_id", "ref", "sand_batch", "batch_code"),
            ("moisture_bp", "int"),
            ("permeability", "int"),
            ("green_strength_dkpa", "int"),
            ("clay_bp", "int"),
            ("verdict", "member", specs.SAND_VERDICTS, None),
            ("tested_at", "text"),
            _ACTOR,
            _NOTES,
        ),
    ),
    recorded_section(
        "sand_events",
        "sand_event",
        (
            _CODE,
            ("batch_id", "ref", "sand_batch", "batch_code"),
            ("kind", "member", specs.SAND_EVENT_KINDS, None),
            ("mass_g", "int"),
            _NOTES,
            ("mold_id", "opt_ref", "mold", "mold_code"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "mold_sand_consumption",
        "mold_sand_consumption",
        (
            ("mold_id", "ref", "mold", "mold_code"),
            ("batch_id", "ref", "sand_batch", "batch_code"),
            ("mass_g", "int"),
            ("cost_milli_cents", "int0"),
            ("test_code", "text0"),
            _ACTOR,
        ),
        audit_field="mold_code",
    ),
    recorded_section(
        "spectrometer_readings",
        "spectrometer_reading",
        (
            _CODE,
            _HEAT,
            ("sample_kind", "member", specs.SAMPLE_KINDS, None),
            ("taken_at", "text"),
            _ACTOR,
            _NOTES,
        ),
        nested_specs=(
            (
                "elements",
                "reading_element",
                "reading_id",
                (("element", "element"), ("ppm", "int")),
            ),
        ),
    ),
    recorded_section(
        "heat_decisions",
        "heat_decision",
        (
            _CODE,
            _HEAT,
            ("reading_id", "opt_ref", "spectrometer_reading", "reading_code"),
            ("decision", "member", specs.HEAT_DECISIONS, None),
            ("reason", "text0"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "correction_additions",
        "correction_addition",
        (
            _CODE,
            _HEAT,
            ("element", "element"),
            ("grams", "int"),
            ("grade_bp", "int"),
            ("recovery_bp", "int"),
            ("predicted_ppm", "int"),
            _ACTOR,
        ),
    ),
)


CREW_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "employees",
        "employee",
        (
            _CODE,
            ("name", "text"),
            ("role", "member", specs.EMPLOYEE_ROLES, None),
            ("rate_cents_per_minute", "int0"),
            ("status", "member", specs.EMPLOYEE_STATUSES, "active"),
            ("hired_on", "opt_text"),
        ),
        nested_specs=(
            (
                "skills",
                "employee_skill",
                "employee_id",
                (
                    ("skill", "member", specs.SKILLS, None),
                    ("level", "int"),
                    ("certified_until", "opt_text"),
                ),
            ),
        ),
    ),
    recorded_section(
        "shifts",
        "shift",
        (
            _CODE,
            ("name", "text"),
            ("start_minute", "int"),
            ("end_minute", "int"),
        ),
    ),
    recorded_section(
        "shift_rosters",
        "shift_roster",
        (
            _CODE,
            ("employee_id", "ref", "employee", "employee_code"),
            ("shift_id", "ref", "shift", "shift_code"),
            ("work_date", "text"),
        ),
        created=False,
    ),
    recorded_section(
        "labour_bookings",
        "labour_booking",
        (
            _CODE,
            ("employee_id", "ref", "employee", "employee_code"),
            ("target_kind", "member", specs.LABOUR_TARGETS, None),
            _OPT_HEAT,
            ("order_id", "opt_ref", "order", "order_code"),
            ("work_order_id", "opt_ref", "work_order", "work_order_code"),
            ("lot_id", "opt_ref", "lot", "lot_code"),
            ("step", "text0"),
            ("work_date", "text"),
            ("minutes", "int"),
            ("regular_minutes", "int"),
            ("overtime_minutes", "int0"),
            ("rate_cents_per_minute", "int0"),
            ("cost_milli_cents", "int0"),
            _ACTOR,
        ),
    ),
)


SAFETY_RMA_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "incidents",
        "incident",
        (
            _CODE,
            ("kind", "member", specs.INCIDENT_KINDS, None),
            ("severity", "member", specs.INCIDENT_SEVERITIES, None),
            ("occurred_at", "text"),
            ("location", "text0"),
            ("description", "text"),
            ("employee_code", "text0"),
            ("status", "member", specs.INCIDENT_STATUSES, "open"),
            ("corrective_action", "text0"),
            _ACTOR,
            ("closed_at", "opt_text"),
        ),
    ),
    recorded_section(
        "permits",
        "permit",
        (
            _CODE,
            ("name", "text"),
            ("kind", "member", specs.PERMIT_KINDS, None),
            ("issuer", "text0"),
            ("valid_from", "text"),
            ("expires_on", "text"),
            ("asset_kind", "text0"),
            ("asset_code", "text0"),
            ("status", "member", specs.PERMIT_STATUSES, "active"),
        ),
    ),
    recorded_section(
        "emissions_readings",
        "emissions_reading",
        (
            _CODE,
            ("permit_id", "opt_ref", "permit", "permit_code"),
            ("pollutant", "text"),
            ("measured_milli", "int"),
            ("limit_milli", "int"),
            ("unit", "text0"),
            ("verdict", "text"),
            ("taken_at", "text"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "equipment_inspections",
        "equipment_inspection",
        (
            _CODE,
            ("equipment_kind", "member", specs.EQUIPMENT_KINDS, None),
            ("equipment_code", "text"),
            ("due_on", "text"),
            ("inspected_on", "opt_text"),
            ("result", "opt_member", specs.INSPECTION_RESULTS),
            ("inspector", "text0"),
            _NOTES,
        ),
    ),
)


def _import_customer_return(store: Store, actor: str, raw: Any, index: int) -> None:
    """Restore one return; its lines name lots, resolved against the
    return's own shipment so no shipment-line row id crosses databases."""
    data = row(
        raw,
        "customer_returns",
        index,
        {
            "code",
            "customer_code",
            "shipment_code",
            "invoice_code",
            "status",
            "reason_code",
            "notes",
            "received_at",
            "actor",
            "created_at",
            "lines",
        },
    )
    shipment_id = resolve(store, "shipment", _text(data, "shipment_code"))
    return_id = insert_recorded(
        store,
        "customer_return",
        {
            "code": _text(data, "code"),
            "customer_id": resolve(store, "customer", _text(data, "customer_code")),
            "shipment_id": shipment_id,
            "invoice_id": resolve(store, "invoice", _opt_text(data, "invoice_code")),
            "status": _member(data, "status", specs.RMA_STATUSES, "authorised"),
            "reason_code": specs.check_member(
                _text(data, "reason_code"), specs.REASON_CODES, "reason_code"
            ),
            "notes": _opt_text(data, "notes") or "",
            "received_at": _opt_text(data, "received_at"),
            "actor": _text(data, "actor"),
            "created_at": _opt_text(data, "created_at") or utc_now(),
        },
        _text(data, "code"),
    )
    for j, item in enumerate(nested(data, "lines", "customer_returns", index)):
        line = row(
            item,
            f"customer_returns[{index}].lines",
            j,
            {
                "lot_code",
                "quantity",
                "received_quantity",
                "disposition",
                "credit_note_code",
                "notes",
            },
        )
        found = store.one(
            "SELECT sl.id FROM shipment_lines sl JOIN lots l ON l.id = sl.lot_id "
            "WHERE sl.shipment_id = ? AND l.code = ?",
            (shipment_id, _text(line, "lot_code")),
        )
        if found is None:
            raise NotFoundError(f"lot {_text(line, 'lot_code')} not on the return shipment")
        insert_recorded(
            store,
            "return_line",
            {
                "return_id": return_id,
                "shipment_line_id": int(found["id"]),
                "quantity": _int(line, "quantity"),
                "received_quantity": _opt_int(line, "received_quantity"),
                "disposition": _member(line, "disposition", specs.RMA_DISPOSITIONS, "pending"),
                "credit_note_id": resolve(
                    store, "credit_note", _opt_text(line, "credit_note_code")
                ),
                "notes": _opt_text(line, "notes") or "",
            },
        )
    store.audit(actor, "import", "customer_return", _text(data, "code"))


RETURN_SECTIONS: tuple[tuple[str, Handler], ...] = (("customer_returns", _import_customer_return),)


AGREEMENT_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "quality_agreements",
        "quality_agreement",
        (
            _CODE,
            ("customer_id", "ref", "customer", "customer_code"),
            ("part_number", "text0"),
            ("title", "text"),
            ("status", "member", specs.AGREEMENT_STATUSES, "draft"),
            ("effective_from", "text"),
            ("effective_to", "opt_text"),
            ("review_due_on", "opt_text"),
            ("owner", "text0"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "agreement_clauses",
        "agreement_clause",
        (
            _CODE,
            ("agreement_id", "ref", "quality_agreement", "agreement_code"),
            ("clause_kind", "member", specs.CLAUSE_KINDS, None),
            ("limit_value", "opt_int"),
            ("description", "text0"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "agreement_reviews",
        "agreement_review",
        (
            _CODE,
            ("agreement_id", "ref", "quality_agreement", "agreement_code"),
            ("reviewed_on", "text"),
            ("reviewer", "text"),
            ("outcome", "member", specs.REVIEW_OUTCOMES, None),
            ("measured_ppm", "opt_int"),
            _NOTES,
            _ACTOR,
        ),
    ),
)


UNCERTAINTY_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "uncertainty_budgets",
        "uncertainty_budget",
        (
            _CODE,
            ("instrument_id", "ref", "instrument", "instrument_code"),
            ("measured_on", "text"),
            ("measurand", "text"),
            ("coverage_k", "int"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "uncertainty_components",
        "uncertainty_component",
        (
            _CODE,
            ("budget_id", "ref", "uncertainty_budget", "budget_code"),
            ("source", "member", specs.UNCERTAINTY_SOURCES, None),
            ("distribution", "member", specs.UNCERTAINTY_DISTRIBUTIONS, None),
            ("half_width_milli", "int"),
            ("basis", "text0"),
            _ACTOR,
        ),
    ),
)


LINE_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "moulding_lines",
        "moulding_line",
        (
            _CODE,
            ("name", "text"),
            ("status", "member", specs.LINE_STATUSES, "active"),
            ("shift_minutes", "int"),
            ("planned_downtime_minutes", "int"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "line_stations",
        "line_station",
        (
            _CODE,
            ("line_id", "ref", "moulding_line", "line_code"),
            ("sequence", "int"),
            ("station_kind", "member", specs.STATION_KINDS, None),
            ("cycle_seconds", "int"),
            ("operators", "int"),
            ("parallel_units", "int"),
            _ACTOR,
        ),
    ),
)


WELD_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "weld_repairs",
        "weld_repair",
        (
            _CODE,
            ("lot_id", "ref", "lot", "lot_code"),
            ("defect", "text"),
            ("procedure_code", "text"),
            ("welder", "text0"),
            ("customer_approved", "int"),
            ("status", "member", specs.WELD_REPAIR_STATUSES, "planned"),
            ("planned_on", "text"),
            ("welded_on", "opt_text"),
            ("inspection_method", "text0"),
            ("inspection_result", "text0"),
            _ACTOR,
        ),
    ),
)


TREATMENT_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "melt_treatments",
        "melt_treatment",
        (
            _CODE,
            ("heat_id", "ref", "heat", "heat_code"),
            ("kind", "member", specs.MELT_TREATMENT_KINDS, None),
            ("agent", "text"),
            ("addition_g", "int"),
            ("treated_at", "text"),
            ("fade_minutes", "int"),
            ("ladle", "text0"),
            _ACTOR,
        ),
    ),
)


LOCATION_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "tooling_locations",
        "tooling_location",
        (
            _CODE,
            ("tooling_id", "ref", "tooling", "tooling_code"),
            ("location", "text"),
            ("reason", "text0"),
            ("moved_on", "text"),
            _ACTOR,
        ),
    ),
)


TRIAL_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "sample_trials",
        "sample_trial",
        (
            _CODE,
            ("customer_id", "ref", "customer", "customer_code"),
            ("part_number", "text"),
            ("alloy_id", "opt_ref", "alloy", "alloy_code"),
            ("quantity_planned", "int"),
            ("quantity_poured", "int"),
            ("quantity_good", "int"),
            ("status", "member", specs.TRIAL_STATUSES, "planned"),
            ("planned_on", "text"),
            ("poured_on", "opt_text"),
            ("submitted_on", "opt_text"),
            ("decided_on", "opt_text"),
            ("findings", "text0"),
            _ACTOR,
        ),
    ),
)


SWITCHING_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "inspection_switching",
        "inspection_switching",
        (
            ("plan_id", "ref", "inspection_plan", "plan_code"),
            ("severity", "member", specs.SWITCHING_SEVERITIES, "normal"),
            ("consecutive_accepts", "int"),
            ("recent_outcomes", "text0"),
            ("updated_on", "text"),
            _ACTOR,
        ),
        audit_field="plan_code",
    ),
    recorded_section(
        "switching_outcomes",
        "switching_outcome",
        (
            _CODE,
            ("plan_id", "ref", "inspection_plan", "plan_code"),
            ("outcome", "member", ("accepted", "rejected"), None),
            ("severity_before", "member", specs.SWITCHING_SEVERITIES, "normal"),
            ("severity_after", "member", specs.SWITCHING_SEVERITIES, "normal"),
            ("recorded_on", "text"),
            _ACTOR,
        ),
    ),
)


DEVIATION_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "deviation_requests",
        "deviation_request",
        (
            _CODE,
            ("customer_id", "ref", "customer", "customer_code"),
            ("part_number", "text"),
            ("description", "text"),
            ("reason", "text0"),
            ("quantity_limit", "int"),
            ("quantity_used", "int"),
            ("status", "member", specs.DEVIATION_STATUSES, "requested"),
            ("requested_on", "text"),
            ("decided_on", "opt_text"),
            ("decided_by", "text0"),
            ("expires_on", "opt_text"),
            _ACTOR,
        ),
    ),
)


CLAIM_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "supplier_claims",
        "supplier_claim",
        (
            _CODE,
            ("supplier_id", "ref", "supplier", "supplier_code"),
            ("category", "member", specs.CLAIM_CATEGORIES, None),
            ("description", "text"),
            ("claimed_cents", "int"),
            ("recovered_cents", "opt_int"),
            ("status", "member", specs.CLAIM_STATUSES, "draft"),
            ("opened_on", "text"),
            ("submitted_on", "opt_text"),
            ("settled_on", "opt_text"),
            ("reference", "text0"),
            _ACTOR,
        ),
    ),
)


EIGHT_D_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "eight_d_reports",
        "eight_d_report",
        (
            _CODE,
            ("title", "text"),
            ("customer_code", "text0"),
            ("part_number", "text0"),
            ("status", "member", specs.EIGHT_D_STATUSES, "open"),
            ("opened_on", "text"),
            ("due_on", "opt_text"),
            ("closed_on", "opt_text"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "eight_d_disciplines",
        "eight_d_discipline",
        (
            _CODE,
            ("report_id", "ref", "eight_d_report", "report_code"),
            ("discipline", "member", specs.EIGHT_D_DISCIPLINES, None),
            ("owner", "text0"),
            ("due_on", "opt_text"),
            ("status", "member", specs.DISCIPLINE_STATUSES, "pending"),
            ("evidence", "text0"),
            ("completed_on", "opt_text"),
            _ACTOR,
        ),
    ),
)


FAI_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "first_article_inspections",
        "first_article_inspection",
        (
            _CODE,
            ("part_number", "text"),
            ("tooling_id", "opt_ref", "tooling", "tooling_code"),
            ("reason", "member", specs.FAI_REASONS, None),
            ("disposition", "member", specs.FAI_DISPOSITIONS, "open"),
            ("disposition_by", "text0"),
            ("disposition_on", "opt_text"),
            ("notes", "text0"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "fai_dimensions",
        "fai_dimension",
        (
            _CODE,
            ("fai_id", "ref", "first_article_inspection", "fai_code"),
            (
                "characteristic_id",
                "opt_ref",
                "special_characteristic",
                "characteristic_code",
            ),
            ("name", "text"),
            ("nominal_um", "int"),
            ("tolerance_um", "int"),
            ("measured_um", "opt_int"),
            _ACTOR,
        ),
    ),
)


REQUIREMENT_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "customer_requirements",
        "customer_requirement",
        (
            _CODE,
            ("customer_id", "ref", "customer", "customer_code"),
            ("category", "member", specs.CSR_CATEGORIES, None),
            ("requirement", "text"),
            ("source_document", "text0"),
            ("implementation", "text0"),
            ("status", "member", specs.CSR_STATUSES, "identified"),
            ("review_due_on", "opt_text"),
            ("last_reviewed_on", "opt_text"),
            _ACTOR,
        ),
    ),
)


CHARACTERISTIC_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "special_characteristics",
        "special_characteristic",
        (
            _CODE,
            ("part_number", "text"),
            ("name", "text"),
            ("class", "member", specs.CHARACTERISTIC_CLASSES, None),
            ("control_method", "member", specs.CONTROL_METHODS, None),
            ("reaction_plan", "member", specs.REACTION_PLANS, None),
            ("specification", "text0"),
            ("source", "text0"),
            ("status", "member", specs.CHARACTERISTIC_STATUSES, "active"),
            _ACTOR,
        ),
    ),
)


SUPPLIER_PPAP_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "supplier_ppap_links",
        "supplier_ppap_link",
        (
            _CODE,
            ("supplier_id", "ref", "supplier", "supplier_code"),
            ("submission_id", "opt_ref", "ppap_submission", "submission_code"),
            ("part_number", "text0"),
            ("scope", "member", specs.SUPPLIER_PPAP_SCOPES, None),
            ("status", "member", specs.SUPPLIER_PPAP_STATUSES, "required"),
            ("due_on", "opt_text"),
            ("approved_on", "opt_text"),
            ("expires_on", "opt_text"),
            ("reference", "text0"),
            _ACTOR,
        ),
    ),
)

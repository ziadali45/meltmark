"""Shared bundle-row validation and recorded-state insertion.

Import restores recorded state by business code: references are resolved
to row ids here, vocabulary and field shapes are checked loudly, and no
section re-implements that plumbing. Table names come from the closed
mapping below, never from bundle content."""

import sqlite3
from collections.abc import Callable
from typing import Any

from meltmark import specs
from meltmark.bundle_tables import PLANT_TABLES, REGISTER_TABLES
from meltmark.errors import ConflictError, NotFoundError, ValidationError
from meltmark.store import Store, require_identifier, utc_now

# One bundle section handler: restore one row, raising a typed error the
# importer reports against that row's section and index.
Handler = Callable[[Store, str, Any, int], None]

TABLES = {
    "alloy": "alloys",
    "customer": "customers",
    "tooling": "tooling",
    "furnace": "furnaces",
    "order": "orders",
    "heat": "heats",
    "ladle": "ladles",
    "mold": "molds",
    "core": "cores",
    "pour": "pours",
    "lot": "lots",
    "treatment_unit": "treatment_units",
    "treatment_cycle": "treatment_cycles",
    "inspection_plan": "inspection_plans",
    "inspection": "inspections",
    "nonconformance": "nonconformances",
    "material_lot": "material_lots",
    "maintenance_plan": "maintenance_plans",
    "work_order": "work_orders",
    "pour_mold": "pour_molds",
    "pour_reading": "pour_readings",
    "return_consumption": "return_consumptions",
    "route_step": "route_steps",
    "plan_check": "plan_checks",
    "inspection_result": "inspection_results",
    "meter_reading": "meter_readings",
    "energy_entry": "energy_entries",
    "relining_record": "relining_records",
    "audit_entry": "audit",
    "material_chemistry": "material_chemistry",
    "material_consumption": "material_consumptions",
    "material_adjustment": "material_adjustments",
    "rate_card": "rate_cards",
    "quotation": "quotations",
    "quote_line": "quote_lines",
    "supplier": "suppliers",
    "purchase_order": "purchase_orders",
    "po_line": "po_lines",
    "goods_receipt": "goods_receipts",
    "shipment": "shipments",
    "shipment_line": "shipment_lines",
    "invoice": "invoices",
    "invoice_line": "invoice_lines",
    "credit_note": "credit_notes",
    "payment": "payments",
    "payment_allocation": "payment_allocations",
    "schedule_entry": "schedule_entries",
    "schedule_change": "schedule_changes",
    "scrap_event": "scrap_events",
    "sand_batch": "sand_batches",
    "sand_test": "sand_tests",
    "sand_event": "sand_events",
    "mold_sand_consumption": "mold_sand_consumption",
    "spectrometer_reading": "spectrometer_readings",
    "reading_element": "reading_elements",
    "heat_decision": "heat_decisions",
    "correction_addition": "correction_additions",
    "employee": "employees",
    "employee_skill": "employee_skills",
    "shift": "shifts",
    "shift_roster": "shift_rosters",
    "labour_booking": "labour_bookings",
    "incident": "incidents",
    "permit": "permits",
    "emissions_reading": "emissions_readings",
    "equipment_inspection": "equipment_inspections",
    "customer_return": "customer_returns",
    "return_line": "return_lines",
    "tooling_profile": "tooling_profiles",
    "tooling_inspection": "tooling_inspections",
    "tooling_repair": "tooling_repairs",
    "tooling_dimension": "tooling_dimensions",
    "tooling_dimension_reading": "tooling_dimension_readings",
    "tooling_usage": "tooling_usage",
    "core_machine": "core_machines",
    "core_recipe": "core_recipes",
    "core_production": "core_production",
    "core_defect": "core_defects",
    "core_issue": "core_issues",
    "core_assembly_check": "core_assembly_checks",
    "refractory_material": "refractory_materials",
    "furnace_campaign": "furnace_campaigns",
    "refractory_consumption": "refractory_consumption",
    "lining_reading": "lining_readings",
    "power_reading": "power_readings",
    "spc_series": "spc_series",
    "spc_point": "spc_points",
    "count_session": "count_sessions",
    "count_line": "count_lines",
    "inventory_adjustment": "inventory_adjustments",
    "standard_cost": "standard_costs",
    "cost_rates": "cost_rates",
    "count_schedule": "count_schedules",
    "part_revision": "part_revisions",
    "engineering_change": "engineering_changes",
    "change_impact": "change_impacts",
    "warehouse_bin": "warehouse_bins",
    "finished_stock": "finished_stock",
    "stock_movement": "stock_movements",
    "dispatch_staging": "dispatch_staging",
    "instrument": "instruments",
    "calibration": "calibrations",
    "supplier_audit": "supplier_audits",
    "supplier_approval": "supplier_approvals",
    "supplier_corrective_action": "supplier_corrective_actions",
    "training_course": "training_courses",
    "training_record": "training_records",
    "competency_requirement": "competency_requirements",
    "controlled_document": "controlled_documents",
    "document_approval": "document_approvals",
    "document_link": "document_links",
    "document_usage": "document_usage",
    "waste_record": "waste_records",
    "utility_reading": "utility_readings",
    "environmental_target": "environmental_targets",
    "recall_drill": "recall_drills",
    "fmea_study": "fmea_studies",
    "fmea_item": "fmea_items",
    "control_plan": "control_plans",
    "control_plan_line": "control_plan_lines",
    "pack_spec": "pack_specs",
    "packed_unit": "packed_units",
    "label_check": "label_checks",
    "internal_audit": "internal_audits",
    "audit_finding": "audit_findings",
    "msa_study": "msa_studies",
    "msa_reading": "msa_readings",
    "ppap_submission": "ppap_submissions",
    "ppap_element": "ppap_elements",
    "customer_complaint": "customer_complaints",
    "lpa_check": "lpa_checks",
    "lpa_item": "lpa_items",
    "apqp_programme": "apqp_programmes",
    "apqp_deliverable": "apqp_deliverables",
    "apqp_gate": "apqp_gates",
    "apqp_milestone": "apqp_milestones",
    "launch_readiness_item": "launch_readiness_items",
    "quality_cost_entry": "quality_cost_entries",
    "quality_cost_target": "quality_cost_targets",
    "energy_budget": "energy_budgets",
    "energy_review": "energy_reviews",
    "energy_review_action": "energy_review_actions",
    "supplier_development_plan": "supplier_development_plans",
    "supplier_visit": "supplier_visits",
    "supplier_improvement_project": "supplier_improvement_projects",
    "supplier_phase_out": "supplier_phase_outs",
    "charge_profile": "charge_profiles",
    "charge_profile_line": "charge_profile_lines",
    "mrp_run": "mrp_runs",
    "mrp_requirement": "mrp_requirements",
    "capacity_resource": "capacity_resources",
    "part_routing": "part_routings",
    "capacity_scenario": "capacity_scenarios",
    "capacity_demand": "capacity_demands",
    "capacity_evaluation": "capacity_evaluations",
    "customer_scorecard": "customer_scorecards",
    "scorecard_metric": "scorecard_metrics",
    "scorecard_action": "scorecard_actions",
    "warranty_claim": "warranty_claims",
    "containment_plan": "containment_plans",
    "containment_inspection": "containment_inspections",
    "shift_record": "shift_records",
    "downtime_event": "downtime_events",
    "lpa_schedule": "lpa_schedules",
    "lpa_question": "lpa_questions",
    "lpa_completion": "lpa_completions",
    "ht_qualification": "ht_qualifications",
    "ht_survey": "ht_surveys",
    "lining_campaign": "lining_campaigns",
    "lining_wear_check": "lining_wear_checks",
    "lining_patch": "lining_patches",
    "validation_protocol": "validation_protocols",
    "validation_criterion": "validation_criteria",
    "validation_run": "validation_runs",
    "validation_measurement": "validation_measurements",
    "shift_handover": "shift_handovers",
    "handover_item": "handover_items",
    "emission_factor": "emission_factors",
    "carbon_target": "carbon_targets",
    "quality_agreement": "quality_agreements",
    "agreement_clause": "agreement_clauses",
    "agreement_review": "agreement_reviews",
    "uncertainty_budget": "uncertainty_budgets",
    "uncertainty_component": "uncertainty_components",
    "moulding_line": "moulding_lines",
    "line_station": "line_stations",
    "supplier_ppap_link": "supplier_ppap_links",
    "special_characteristic": "special_characteristics",
    "customer_requirement": "customer_requirements",
    "first_article_inspection": "first_article_inspections",
    "fai_dimension": "fai_dimensions",
    "eight_d_report": "eight_d_reports",
    "eight_d_discipline": "eight_d_disciplines",
    "supplier_claim": "supplier_claims",
    "deviation_request": "deviation_requests",
    "inspection_switching": "inspection_switching",
    "switching_outcome": "switching_outcomes",
    "sample_trial": "sample_trials",
    "tooling_location": "tooling_locations",
    "melt_treatment": "melt_treatments",
    "weld_repair": "weld_repairs",
    "ndt_examination": "ndt_examinations",
    "ndt_indication": "ndt_indications",
    "mech_test_batch": "mech_test_batches",
    "mech_specimen": "mech_specimens",
    "micro_sample": "micro_samples",
    "micro_field": "micro_fields",
    "gating_design": "gating_designs",
    "gating_trial": "gating_trials",
    "curve_sample": "curve_samples",
    "curve_point": "curve_points",
    "material_declaration": "material_declarations",
    "declared_substance": "declared_substances",
    "lifting_equipment": "lifting_equipment",
    "lifting_inspection": "lifting_inspections",
    "vibration_survey": "vibration_surveys",
    "vibration_reading": "vibration_readings",
    "oil_sample": "oil_samples",
    "oil_metal": "oil_metals",
    "kaizen_suggestion": "kaizen_suggestions",
    "kaizen_action": "kaizen_actions",
    "five_s_audit": "five_s_audits",
    "five_s_score": "five_s_scores",
    "silica_sample": "silica_samples",
    "silica_reading": "silica_readings",
    "noise_survey": "noise_surveys",
    "noise_reading": "noise_readings",
    "heat_stress_survey": "heat_stress_surveys",
    "heat_stress_reading": "heat_stress_readings",
    "respirator_fit_test": "respirator_fit_tests",
    "respirator_fit_exercise": "respirator_fit_exercises",
    "loto_procedure": "loto_procedures",
    "loto_energy_source": "loto_energy_sources",
    "loto_audit": "loto_audits",
    "hot_work_permit": "hot_work_permits",
    "hot_work_check": "hot_work_checks",
    "dust_inspection": "dust_inspections",
    "dust_finding": "dust_findings",
    "forklift_inspection": "forklift_inspections",
    "forklift_finding": "forklift_findings",
    "sequence_plan": "sequence_plans",
    "sequence_step": "sequence_steps",
    "changeover_rule": "changeover_rules",
    "charge_plan": "charge_plans",
    "charge_candidate": "charge_candidates",
    "charge_blend": "charge_blends",
    "cooling_system": "cooling_systems",
    "water_test": "water_tests",
    "water_treatment": "water_treatments",
    "compressor": "compressors",
    "air_leak": "air_leaks",
    "air_reading": "air_readings",
    "burner": "burners",
    "flue_reading": "flue_readings",
    "burner_safety_test": "burner_safety_tests",
    "quench_tank": "quench_tanks",
    "quench_test": "quench_tests",
    "quench_load": "quench_loads",
    "blast_machine": "blast_machines",
    "blast_run": "blast_runs",
    "media_topup": "media_topups",
    "induction_coil": "induction_coils",
    "coil_test": "coil_tests",
    "coil_repair": "coil_repairs",
    "coating_line": "coating_lines",
    "coating_run": "coating_runs",
    "coating_material": "coating_materials",
    "reclaimer": "reclaimers",
    "reclaim_batch": "reclaim_batches",
    "reclaim_energy": "reclaim_energy",
    "core_store": "core_stores",
    "core_batch": "core_batches",
    "core_store_reading": "core_store_readings",
    "fettling_cell": "fettling_cells",
    "wheel_check": "wheel_checks",
    "fettling_shift": "fettling_shifts",
    "shakeout_line": "shakeout_lines",
    "shakeout_run": "shakeout_runs",
    "sand_return": "sand_returns",
    "dispatch_bay": "dispatch_bays",
    "loading": "loadings",
    "bay_check": "bay_checks",
    **PLANT_TABLES,
    **REGISTER_TABLES,
}


def row(value: Any, section: str, index: int, fields: set[str]) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ValidationError(f"{section}[{index}] must be an object")
    unknown = set(value) - fields
    if unknown:
        raise ValidationError(f"{section}[{index}] has unknown fields: {sorted(unknown)}")
    return value


def text(data: dict[str, Any], field: str) -> str:
    value = data.get(field)
    if not isinstance(value, str):
        raise ValidationError(f"field {field} must be text, got {value!r}")
    return value


def integer(data: dict[str, Any], field: str) -> int:
    value = data.get(field)
    if not isinstance(value, int) or isinstance(value, bool):
        raise ValidationError(f"field {field} must be an integer, got {value!r}")
    return value


def opt_int(data: dict[str, Any], field: str) -> int | None:
    return None if data.get(field) is None else integer(data, field)


def opt_text(data: dict[str, Any], field: str) -> str | None:
    return None if data.get(field) is None else text(data, field)


def member(data: dict[str, Any], field: str, allowed: tuple[str, ...], default: str) -> str:
    """One vocabulary field with its recorded-state default, validated."""
    return specs.check_member(opt_text(data, field) or default, allowed, field)


def created_at(data: dict[str, Any]) -> str:
    return opt_text(data, "created_at") or utc_now()


def nested(data: dict[str, Any], field: str, section: str, index: int) -> list[Any]:
    value = data.get(field, [])
    if not isinstance(value, list):
        raise ValidationError(f"{section}[{index}].{field} must be a list")
    return value


def resolve(store: Store, what: str, code: str | None) -> int | None:
    """Business code -> row id, or None for an absent optional reference."""
    if code is None:
        return None
    found = store.one(f"SELECT id FROM {TABLES[what]} WHERE code = ?", (code,))
    if found is None:
        raise NotFoundError(f"{what} not found: {code}")
    return int(found["id"])


# A field spec is (column, kind, *args): text/int/opt_int/opt_text/created
# read the same-named bundle field; int0 defaults to 0; member takes
# (allowed, default) with default None meaning required; opt_member takes
# (allowed,); ref/opt_ref take (what, source_field) and resolve a code;
# element validates a chemistry symbol.
Field = tuple[Any, ...]
# The asset pair every energy/maintenance section carries, declared once.
ASSET_FIELDS: tuple[Field, ...] = (
    ("asset_kind", "member", specs.ASSET_KINDS, None),
    ("asset_code", "text"),
)
# Fields nearly every bundle section carries, declared once.
CODE_FIELD: Field = ("code", "text")
ACTOR_FIELD: Field = ("actor", "text")
NOTES_FIELD: Field = ("notes", "text0")
# The customer reference every commercial section carries.
CUSTOMER_FIELD: Field = ("customer_id", "ref", "customer", "customer_code")
LOT_FIELD: Field = ("lot_id", "ref", "lot", "lot_code")
# The part number and heat reference production/quality sections carry.
PART_FIELD: Field = ("part_number", "text")
HEAT_FIELD: Field = ("heat_id", "ref", "heat", "heat_code")
OPT_HEAT_FIELD: Field = ("heat_id", "opt_ref", "heat", "heat_code")
# Recurring section fields, declared once for the importing modules.
PART0_FIELD: Field = ("part_number", "text0")
DESCRIPTION_FIELD: Field = ("description", "text")
DESCRIPTION0_FIELD: Field = ("description", "text0")
INSPECTED_FIELD: Field = ("inspected_on", "text")
SUPPLIER_FIELD: Field = ("supplier_id", "ref", "supplier", "supplier_code")
CLOSED_FIELD: Field = ("closed_on", "opt_text")
COMPLETED_FIELD: Field = ("completed_on", "opt_text")
NEXT_DUE_FIELD: Field = ("next_due_on", "opt_text")
SURVEYED_FIELD: Field = ("surveyed_on", "text")
CUSTOMER_CODE_FIELD: Field = ("customer_code", "text")
CUSTOMER_CODE0_FIELD: Field = ("customer_code", "text0")
EXPIRES_FIELD: Field = ("expires_on", "opt_text")
INTERVAL_FIELD: Field = ("interval_days", "int")
ALLOY_CODE0_FIELD: Field = ("alloy_code", "text0")
APPROVED_BY_FIELD: Field = ("approved_by", "text0")
RECEIVED_FIELD: Field = ("received_on", "text")
DECIDED_FIELD: Field = ("decided_on", "opt_text")
AMOUNT_FIELD: Field = ("amount_cents", "int")
OPT_LOT_FIELD: Field = ("lot_id", "opt_ref", "lot", "lot_code")
APPROVED_ON_FIELD: Field = ("approved_on", "opt_text")
MEASURED_FIELD: Field = ("measured_on", "text")
MOLD_FIELD: Field = ("mold_id", "ref", "mold", "mold_code")
OPT_MOLD_FIELD: Field = ("mold_id", "opt_ref", "mold", "mold_code")
ASSET_CODE0_FIELD: Field = ("asset_code", "text0")
SHIFT_MINUTES_FIELD: Field = ("shift_minutes", "int")
RECORDED_AT_FIELD: Field = ("recorded_at", "text")
COMPLETED_AT_FIELD: Field = ("completed_at", "opt_text")
VERIFICATION_FIELD: Field = ("verification", "text0")
SUBMITTED_FIELD: Field = ("submitted_on", "opt_text")
ALLOY_FIELD: Field = ("alloy_id", "ref", "alloy", "alloy_code")
OPT_ALLOY_FIELD: Field = ("alloy_id", "opt_ref", "alloy", "alloy_code")
ORDER_FIELD: Field = ("order_id", "ref", "order", "order_code")
REVIEW_DUE_FIELD: Field = ("review_due_on", "opt_text")
REVIEWED_FIELD: Field = ("reviewed_on", "text")
COST_PER_KG_FIELD: Field = ("cost_cents_per_kg", "int0")
EMPLOYEE_FIELD: Field = ("employee_id", "ref", "employee", "employee_code")
CLOSED_AT_FIELD: Field = ("closed_at", "opt_text")
QUANTITY_GOOD_FIELD: Field = ("quantity_good", "int")
NEXT_DUE_TEXT_FIELD: Field = ("next_due_on", "text")
DECISION_REASON_FIELD: Field = ("decision_reason", "text0")
STARTED_AT_FIELD: Field = ("started_at", "opt_text")
EXAMINED_FIELD: Field = ("examined_on", "text")
# (bundle field, table key, foreign-key column, fields)
Nested = tuple[str, str, str, tuple[Field, ...]]
# Nested tables that carry their own created_at column.
_NESTED_CREATED = {
    "return_consumption",
    "tooling_dimension_reading",
    "core_defect",
    "spc_point",
}


def _field_value(store: Store, data: dict[str, Any], spec: Field) -> Any:
    column, kind = spec[0], spec[1]
    if kind == "text":
        return text(data, column)
    if kind == "int":
        return integer(data, column)
    if kind == "int0":
        return integer(data, column) if column in data else 0
    if kind == "opt_int":
        return opt_int(data, column)
    if kind == "opt_text":
        return opt_text(data, column)
    if kind == "text0":
        return opt_text(data, column) or ""
    if kind == "created":
        return created_at(data)
    if kind == "member":
        allowed, default = spec[2], spec[3]
        if default is None:
            return specs.check_member(text(data, column), allowed, column)
        return member(data, column, allowed, default)
    if kind == "opt_member":
        value = opt_text(data, column)
        return specs.check_member(value, spec[2], column) if value else None
    if kind == "ref":
        return resolve(store, spec[2], text(data, spec[3]))
    if kind == "opt_ref":
        return resolve(store, spec[2], opt_text(data, spec[3]))
    if kind == "element":
        return specs.check_element(text(data, column))
    raise ValidationError(f"unknown bundle field kind {kind!r}")


def _source_fields(fields: tuple[Field, ...]) -> set[str]:
    return {spec[3] if spec[1] in ("ref", "opt_ref") else spec[0] for spec in fields}


def recorded_handler(
    section: str,
    what: str,
    fields: tuple[Field, ...],
    nested_specs: tuple[Nested, ...] = (),
    audit_field: str = "code",
    created: bool = True,
) -> Handler:
    """Build one section handler from its field declaration: validate the
    row shape, restore the recorded values, restore nested rows against
    the new parent id, and audit the import. Sections declare data, not
    procedure, so restoration logic has one home. A created_at column is
    restored implicitly unless the section declares it or opts out."""
    if created and all(spec[0] != "created_at" for spec in fields):
        fields = (*fields, ("created_at", "created"))

    def handle(store: Store, actor: str, raw: Any, index: int) -> None:
        allowed = _source_fields(fields) | {name for name, *_ in nested_specs}
        data = row(raw, section, index, allowed)
        values = {spec[0]: _field_value(store, data, spec) for spec in fields}
        code = data.get("code") if isinstance(data.get("code"), str) else None
        parent_id = insert_recorded(store, what, values, code)
        for name, sub_what, fk_column, sub_fields in nested_specs:
            if sub_what in _NESTED_CREATED:
                sub_fields = (*sub_fields, ("created_at", "created"))
            for j, item in enumerate(nested(data, name, section, index)):
                entry = row(item, f"{section}[{index}].{name}", j, _source_fields(sub_fields))
                sub_values = {fk_column: parent_id}
                sub_values.update(
                    {spec[0]: _field_value(store, entry, spec) for spec in sub_fields}
                )
                insert_recorded(store, sub_what, sub_values)
        if audit_field:
            store.audit(actor, "import", what, text(data, audit_field))

    return handle


def recorded_section(
    section: str, what: str, fields: tuple[Field, ...], **options: Any
) -> tuple[str, Handler]:
    """One named bundle section: the name is declared once, not twice.

    Options are recorded_handler's nested_specs/audit_field/created.
    """
    return section, recorded_handler(section, what, fields, **options)


def coded_section(
    section: str, what: str, fields: tuple[Field, ...], **options: Any
) -> tuple[str, Handler]:
    """A recorded section for a coded register row: code first,
    notes and actor last, declared once here instead of in
    every section's field tuple."""
    return recorded_section(
        section, what, (CODE_FIELD, *fields, NOTES_FIELD, ACTOR_FIELD), **options
    )


def event_section(
    section: str, what: str, fields: tuple[Field, ...], **options: Any
) -> tuple[str, Handler]:
    """A recorded section for a coded child event row: code
    first and actor last, with no notes column of its own."""
    return recorded_section(section, what, (CODE_FIELD, *fields, ACTOR_FIELD), **options)


def insert_recorded(
    store: Store, what: str, values: dict[str, Any], code: str | None = None
) -> int:
    """Insert one recorded row. Column names are fixed by the caller in
    code and enforced as plain identifiers; only values come from
    the bundle and they stay bound."""
    columns = ", ".join(require_identifier(name, "column") for name in values)
    marks = ", ".join("?" for _ in values)
    try:
        cursor = store.conn.execute(
            f"INSERT INTO {TABLES[what]} ({columns}) VALUES ({marks})",
            tuple(values.values()),
        )
    except sqlite3.IntegrityError as exc:
        raise ConflictError(f"{what} code already exists: {code}") from exc
    return int(cursor.lastrowid or 0)

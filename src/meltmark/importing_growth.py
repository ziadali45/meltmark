"""Bundle import for the growth sections. Recorded state is restored
by business code without re-applying effects: a completed
examination keeps the result its indications derived."""

from meltmark import specs
from meltmark.bundle_rows import ACTOR_FIELD as _ACTOR
from meltmark.bundle_rows import CODE_FIELD as _CODE
from meltmark.bundle_rows import NOTES_FIELD as _NOTES
from meltmark.bundle_rows import Handler, recorded_section

NDT_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "ndt_examinations",
        "ndt_examination",
        (
            _CODE,
            ("lot_id", "opt_ref", "lot", "lot_code"),
            ("part_number", "text"),
            ("method", "member", specs.NDT_METHODS, None),
            ("standard", "text0"),
            ("inspector", "text0"),
            ("examined_on", "text"),
            ("quantity", "int"),
            ("status", "member", specs.NDT_STATUSES, "open"),
            ("result", "opt_member", specs.NDT_RESULTS),
            ("completed_on", "opt_text"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "ndt_indications",
        "ndt_indication",
        (
            _CODE,
            ("examination_id", "ref", "ndt_examination", "examination_code"),
            ("kind", "member", specs.INDICATION_KINDS, None),
            ("size_milli_mm", "int0"),
            ("location", "text0"),
            ("disposition", "member", specs.INDICATION_DISPOSITIONS, None),
            _ACTOR,
        ),
    ),
)


MECHANICAL_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "mech_test_batches",
        "mech_test_batch",
        (
            _CODE,
            ("heat_id", "opt_ref", "heat", "heat_code"),
            ("part_number", "text0"),
            ("alloy_code", "text0"),
            ("standard", "text0"),
            ("lab", "text0"),
            ("tested_on", "text"),
            ("status", "member", specs.MECH_BATCH_STATUSES, "open"),
            ("result", "opt_member", specs.MECH_RESULTS),
            ("completed_on", "opt_text"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "mech_specimens",
        "mech_specimen",
        (
            _CODE,
            ("batch_id", "ref", "mech_test_batch", "batch_code"),
            ("kind", "member", specs.MECH_TEST_KINDS, None),
            ("source", "member", specs.SPECIMEN_SOURCES, None),
            ("tensile_mpa", "opt_int"),
            ("yield_mpa", "opt_int"),
            ("elongation_bp", "opt_int"),
            ("hardness_hb", "opt_int"),
            ("impact_j", "opt_int"),
            ("min_tensile_mpa", "int0"),
            ("min_yield_mpa", "int0"),
            ("min_elongation_bp", "int0"),
            ("verdict", "member", specs.SPECIMEN_VERDICTS, None),
            _ACTOR,
        ),
    ),
)


MICROSTRUCTURE_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "micro_samples",
        "micro_sample",
        (
            _CODE,
            ("heat_id", "opt_ref", "heat", "heat_code"),
            ("part_number", "text0"),
            ("alloy_code", "text0"),
            ("location", "text0"),
            ("etchant", "member", specs.ETCHANTS, "nital"),
            ("prepared_on", "text"),
            ("target_nodularity_bp", "int0"),
            ("ferrite_min_bp", "int0"),
            ("ferrite_max_bp", "int"),
            ("status", "member", specs.MICRO_SAMPLE_STATUSES, "open"),
            ("verdict", "opt_member", specs.MICRO_VERDICTS),
            ("rated_on", "opt_text"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "micro_fields",
        "micro_field",
        (
            _CODE,
            ("sample_id", "ref", "micro_sample", "sample_code"),
            ("magnification", "int"),
            ("graphite_form", "member", specs.GRAPHITE_FORMS, None),
            ("graphite_size", "int"),
            ("nodularity_bp", "int"),
            ("ferrite_bp", "int"),
            ("pearlite_bp", "int"),
            _ACTOR,
        ),
    ),
)


GATING_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "gating_designs",
        "gating_design",
        (
            _CODE,
            ("part_number", "text"),
            ("revision", "text"),
            ("system", "member", specs.GATING_SYSTEMS, None),
            ("sprue_area_mm2", "int"),
            ("runner_area_mm2", "int"),
            ("ingate_area_mm2", "int"),
            ("casting_g", "int"),
            ("gating_g", "int"),
            ("pour_time_s", "int0"),
            ("status", "member", specs.GATING_DESIGN_STATUSES, "draft"),
            ("approved_by", "text0"),
            ("approved_on", "opt_text"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "gating_trials",
        "gating_trial",
        (
            _CODE,
            ("design_id", "ref", "gating_design", "design_code"),
            ("heat_id", "opt_ref", "heat", "heat_code"),
            ("poured_on", "text"),
            ("molds_poured", "int"),
            ("molds_good", "int"),
            ("misruns", "int0"),
            ("verdict", "member", specs.GATING_TRIAL_VERDICTS, None),
            _ACTOR,
        ),
    ),
)


THERMAL_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "curve_samples",
        "curve_sample",
        (
            _CODE,
            ("heat_id", "opt_ref", "heat", "heat_code"),
            ("alloy_code", "text0"),
            ("cup_kind", "member", specs.CUP_KINDS, "plain"),
            ("sampled_on", "text"),
            ("liquidus_min_c", "int0"),
            ("liquidus_max_c", "int"),
            ("status", "member", specs.CURVE_SAMPLE_STATUSES, "recording"),
            ("verdict", "opt_member", specs.CURVE_VERDICTS),
            ("liquidus_c", "opt_int"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "curve_points",
        "curve_point",
        (
            _CODE,
            ("sample_id", "ref", "curve_sample", "sample_code"),
            ("elapsed_s", "int"),
            ("temp_c", "int"),
            _ACTOR,
        ),
    ),
)


DECLARATION_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "material_declarations",
        "material_declaration",
        (
            _CODE,
            ("part_number", "text"),
            ("customer_code", "text0"),
            ("part_weight_g", "int"),
            ("status", "member", specs.DECLARATION_STATUSES, "draft"),
            ("submitted_on", "opt_text"),
            ("decided_on", "opt_text"),
            ("decision_reason", "text0"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "declared_substances",
        "declared_substance",
        (
            _CODE,
            ("declaration_id", "ref", "material_declaration", "declaration_code"),
            ("name", "text"),
            ("cas_number", "text0"),
            ("category", "member", specs.SUBSTANCE_CATEGORIES, None),
            ("mass_g", "int"),
            _ACTOR,
        ),
    ),
)


LIFTING_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "lifting_equipment",
        "lifting_equipment",
        (
            _CODE,
            ("kind", "member", specs.LIFTING_KINDS, None),
            ("description", "text0"),
            ("rated_kg", "int"),
            ("interval_days", "int"),
            ("status", "member", specs.LIFTING_STATUSES, "in_service"),
            ("next_due_on", "opt_text"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "lifting_inspections",
        "lifting_inspection",
        (
            _CODE,
            ("equipment_id", "ref", "lifting_equipment", "equipment_code"),
            ("inspected_on", "text"),
            ("inspector", "text"),
            ("result", "member", specs.LIFTING_RESULTS, None),
            ("defects", "text0"),
            _ACTOR,
        ),
    ),
)


VIBRATION_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "vibration_surveys",
        "vibration_survey",
        (
            _CODE,
            ("machine_code", "text"),
            ("surveyed_on", "text"),
            ("zone_b_milli", "int"),
            ("zone_c_milli", "int"),
            ("zone_d_milli", "int"),
            ("status", "member", specs.SURVEY_STATUSES, "open"),
            ("worst_zone", "opt_member", specs.VIBRATION_ZONES),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "vibration_readings",
        "vibration_reading",
        (
            _CODE,
            ("survey_id", "ref", "vibration_survey", "survey_code"),
            ("point", "text"),
            ("axis", "member", specs.MEASUREMENT_AXES, None),
            ("velocity_milli", "int"),
            ("zone", "member", specs.VIBRATION_ZONES, None),
            _ACTOR,
        ),
    ),
)


OIL_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "oil_samples",
        "oil_sample",
        (
            _CODE,
            ("machine_code", "text"),
            ("sampled_on", "text"),
            ("viscosity_milli", "int"),
            ("viscosity_min_milli", "int"),
            ("viscosity_max_milli", "int"),
            ("water_ppm", "int0"),
            ("max_water_ppm", "int"),
            ("metal_limit_ppm", "int"),
            ("status", "member", specs.OIL_SAMPLE_STATUSES, "open"),
            ("verdict", "opt_member", specs.OIL_VERDICTS),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "oil_metals",
        "oil_metal",
        (
            _CODE,
            ("sample_id", "ref", "oil_sample", "sample_code"),
            ("metal", "member", specs.WEAR_METALS, None),
            ("ppm", "int"),
            _ACTOR,
        ),
    ),
)


KAIZEN_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "kaizen_suggestions",
        "kaizen_suggestion",
        (
            _CODE,
            ("title", "text"),
            ("area", "text0"),
            ("category", "member", specs.KAIZEN_CATEGORIES, None),
            ("proposer", "text"),
            ("submitted_on", "text"),
            ("annual_saving_cents", "int0"),
            ("status", "member", specs.KAIZEN_STATUSES, "submitted"),
            ("decided_on", "opt_text"),
            ("decision_reason", "text0"),
            ("implemented_on", "opt_text"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "kaizen_actions",
        "kaizen_action",
        (
            _CODE,
            ("suggestion_id", "ref", "kaizen_suggestion", "suggestion_code"),
            ("description", "text"),
            ("owner", "text"),
            ("due_on", "opt_text"),
            ("done_on", "opt_text"),
            _ACTOR,
        ),
    ),
)


FIVE_S_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "five_s_audits",
        "five_s_audit",
        (
            _CODE,
            ("area", "text"),
            ("audited_on", "text"),
            ("auditor", "text"),
            ("target_bp", "int"),
            ("status", "member", specs.FIVE_S_STATUSES, "open"),
            ("total_score", "opt_int"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "five_s_scores",
        "five_s_score",
        (
            _CODE,
            ("audit_id", "ref", "five_s_audit", "audit_code"),
            ("pillar", "member", specs.FIVE_S_PILLARS, None),
            ("score", "int"),
            ("findings", "text0"),
            _ACTOR,
        ),
    ),
)


SILICA_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "silica_samples",
        "silica_sample",
        (
            _CODE,
            ("area", "text"),
            ("task", "member", specs.SILICA_TASKS, None),
            ("worker", "text"),
            ("sampled_on", "text"),
            ("shift_minutes", "int"),
            ("limit_ug_m3", "int"),
            ("status", "member", specs.SILICA_STATUSES, "open"),
            ("twa_ug_m3", "opt_int"),
            ("verdict", "opt_member", specs.SILICA_VERDICTS),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "silica_readings",
        "silica_reading",
        (
            _CODE,
            ("sample_id", "ref", "silica_sample", "sample_code"),
            ("period_minutes", "int"),
            ("concentration_ug_m3", "int"),
            ("location", "text0"),
            _ACTOR,
        ),
    ),
)


NOISE_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "noise_surveys",
        "noise_survey",
        (
            _CODE,
            ("area", "text"),
            ("task", "member", specs.NOISE_TASKS, None),
            ("worker", "text"),
            ("surveyed_on", "text"),
            ("shift_minutes", "int"),
            ("criterion_db", "int"),
            ("exchange_db", "int"),
            ("status", "member", specs.NOISE_STATUSES, "open"),
            ("dose_bp", "opt_int"),
            ("twa_db_milli", "opt_int"),
            ("verdict", "opt_member", specs.NOISE_VERDICTS),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "noise_readings",
        "noise_reading",
        (
            _CODE,
            ("survey_id", "ref", "noise_survey", "survey_code"),
            ("period_minutes", "int"),
            ("level_db", "int"),
            ("location", "text0"),
            _ACTOR,
        ),
    ),
)


HEAT_STRESS_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "heat_stress_surveys",
        "heat_stress_survey",
        (
            _CODE,
            ("area", "text"),
            ("category", "member", specs.METABOLIC_CATEGORIES, None),
            ("worker", "text"),
            ("surveyed_on", "text"),
            ("shift_minutes", "int"),
            ("acclimatised", "int"),
            ("limit_wbgt_milli", "int"),
            ("status", "member", specs.HEAT_STRESS_STATUSES, "open"),
            ("avg_wbgt_milli", "opt_int"),
            ("verdict", "opt_member", specs.HEAT_STRESS_VERDICTS),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "heat_stress_readings",
        "heat_stress_reading",
        (
            _CODE,
            ("survey_id", "ref", "heat_stress_survey", "survey_code"),
            ("period_minutes", "int"),
            ("wbgt_milli", "int"),
            ("location", "text0"),
            _ACTOR,
        ),
    ),
)


RESPIRATOR_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "respirator_fit_tests",
        "respirator_fit_test",
        (
            _CODE,
            ("worker", "text"),
            ("area", "text0"),
            ("mask_model", "text"),
            ("mask_size", "text0"),
            ("kind", "member", specs.RESPIRATOR_KINDS, None),
            ("method", "member", specs.FIT_METHODS, None),
            ("tested_on", "text"),
            ("required_factor", "int"),
            ("status", "member", specs.FIT_STATUSES, "open"),
            ("overall_factor", "opt_int"),
            ("verdict", "opt_member", specs.FIT_VERDICTS),
            ("next_due_on", "opt_text"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "respirator_fit_exercises",
        "respirator_fit_exercise",
        (
            _CODE,
            ("test_id", "ref", "respirator_fit_test", "test_code"),
            ("exercise", "member", specs.FIT_EXERCISES, None),
            ("fit_factor", "opt_int"),
            ("result", "text0"),
            _ACTOR,
        ),
    ),
)


LOTO_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "loto_procedures",
        "loto_procedure",
        (
            _CODE,
            ("equipment", "text"),
            ("area", "text0"),
            ("revision", "int"),
            ("status", "member", specs.LOTO_STATUSES, "draft"),
            ("reviewed_on", "opt_text"),
            ("next_review_due_on", "opt_text"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "loto_energy_sources",
        "loto_energy_source",
        (
            _CODE,
            ("procedure_id", "ref", "loto_procedure", "procedure_code"),
            ("energy_kind", "member", specs.LOTO_ENERGY_KINDS, None),
            ("isolation_point", "text"),
            ("lock_device", "text0"),
            ("verification", "text0"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "loto_audits",
        "loto_audit",
        (
            _CODE,
            ("procedure_id", "ref", "loto_procedure", "procedure_code"),
            ("auditor", "text"),
            ("audited_on", "text"),
            ("result", "member", specs.LOTO_AUDIT_RESULTS, None),
            ("findings", "int"),
            _ACTOR,
        ),
    ),
)


HOT_WORK_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "hot_work_permits",
        "hot_work_permit",
        (
            _CODE,
            ("area", "text"),
            ("location", "text0"),
            ("work_kind", "member", specs.HOT_WORK_KINDS, None),
            ("valid_on", "text"),
            ("valid_minutes", "int"),
            ("status", "member", specs.HOT_WORK_STATUSES, "issued"),
            ("fire_watch", "text0"),
            ("started_at", "opt_text"),
            ("work_ended_at", "opt_text"),
            ("watch_ended_at", "opt_text"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "hot_work_checks",
        "hot_work_check",
        (
            _CODE,
            ("permit_id", "ref", "hot_work_permit", "permit_code"),
            ("check_kind", "member", specs.HOT_WORK_CHECKS, None),
            ("result", "member", specs.HOT_WORK_CHECK_RESULTS, None),
            ("checked_by", "text"),
            _ACTOR,
        ),
    ),
)


DUST_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "dust_inspections",
        "dust_inspection",
        (
            _CODE,
            ("unit", "text"),
            ("area", "text0"),
            ("inspected_on", "text"),
            ("differential_pressure_pa", "int"),
            ("inlet_temp_c", "opt_int"),
            ("status", "member", specs.DUST_STATUSES, "open"),
            ("verdict", "opt_member", specs.COLLECTOR_VERDICTS),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "dust_findings",
        "dust_finding",
        (
            _CODE,
            ("inspection_id", "ref", "dust_inspection", "inspection_code"),
            ("component", "member", specs.COLLECTOR_COMPONENTS, None),
            ("condition", "member", specs.COLLECTOR_CONDITIONS, None),
            ("note", "text0"),
            _ACTOR,
        ),
    ),
)


FORKLIFT_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "forklift_inspections",
        "forklift_inspection",
        (
            _CODE,
            ("truck", "text"),
            ("operator", "text"),
            ("inspected_on", "text"),
            ("shift", "text0"),
            ("hour_meter", "opt_int"),
            ("status", "member", specs.FORKLIFT_STATUSES, "open"),
            ("verdict", "opt_member", specs.FORKLIFT_VERDICTS),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "forklift_findings",
        "forklift_finding",
        (
            _CODE,
            ("inspection_id", "ref", "forklift_inspection", "inspection_code"),
            ("component", "member", specs.FORKLIFT_COMPONENTS, None),
            ("condition", "member", specs.FORKLIFT_CONDITIONS, None),
            ("note", "text0"),
            _ACTOR,
        ),
    ),
)


SEQUENCE_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "sequence_plans",
        "sequence_plan",
        (
            _CODE,
            ("furnace_code", "text"),
            ("planned_on", "text"),
            ("status", "member", specs.SEQUENCE_STATUSES, "draft"),
            ("start_minute", "int"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "sequence_steps",
        "sequence_step",
        (
            _CODE,
            ("plan_id", "ref", "sequence_plan", "plan_code"),
            ("position", "int"),
            ("heat_code", "text"),
            ("alloy_family", "member", specs.ALLOY_FAMILIES, None),
            ("charge_kg", "int"),
            ("melt_minutes", "int"),
            ("due_minute", "int"),
            ("status", "member", specs.SEQUENCE_STEP_STATUSES, "planned"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "changeover_rules",
        "changeover_rule",
        (
            _CODE,
            ("from_family", "member", specs.ALLOY_FAMILIES, None),
            ("to_family", "member", specs.ALLOY_FAMILIES, None),
            ("minutes", "int"),
            ("flush_kg", "int0"),
            _ACTOR,
        ),
    ),
)


CHARGE_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "charge_plans",
        "charge_plan",
        (
            _CODE,
            ("alloy_code", "text"),
            ("element", "text"),
            ("total_kg", "int"),
            ("min_bp", "int"),
            ("max_bp", "int"),
            ("status", "member", specs.CHARGE_PLAN_STATUSES, "draft"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "charge_candidates",
        "charge_candidate",
        (
            _CODE,
            ("plan_id", "ref", "charge_plan", "plan_code"),
            ("material", "text"),
            ("cost_cents_per_kg", "int"),
            ("element_bp", "int"),
            ("available_kg", "int"),
            ("carbon_milli_kg_per_kg", "int0"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "charge_blends",
        "charge_blend",
        (
            _CODE,
            ("plan_id", "ref", "charge_plan", "plan_code"),
            ("candidate_code", "text"),
            ("kg", "int"),
            _ACTOR,
        ),
    ),
)


# Every growth import section in dependency order. New growth areas
# register here once instead of widening the import assembler's
# import and spread lists in transfer.py.
GROWTH_SECTIONS: tuple[tuple[str, Handler], ...] = (
    *NDT_SECTIONS,
    *MECHANICAL_SECTIONS,
    *MICROSTRUCTURE_SECTIONS,
    *GATING_SECTIONS,
    *THERMAL_SECTIONS,
    *DECLARATION_SECTIONS,
    *LIFTING_SECTIONS,
    *VIBRATION_SECTIONS,
    *OIL_SECTIONS,
    *KAIZEN_SECTIONS,
    *FIVE_S_SECTIONS,
    *SILICA_SECTIONS,
    *NOISE_SECTIONS,
    *HEAT_STRESS_SECTIONS,
    *RESPIRATOR_SECTIONS,
    *LOTO_SECTIONS,
    *HOT_WORK_SECTIONS,
    *DUST_SECTIONS,
    *FORKLIFT_SECTIONS,
    *SEQUENCE_SECTIONS,
    *CHARGE_SECTIONS,
)

"""Bundle import for the growth sections. Recorded state is restored
by business code without re-applying effects: a completed
examination keeps the result its indications derived."""

from meltmark import specs
from meltmark.bundle_rows import CUSTOMER_CODE0_FIELD as _CUSTOMER_CODE0
from meltmark.bundle_rows import DECIDED_FIELD as _DECIDED
from meltmark.bundle_rows import DECISION_REASON_FIELD as _DECISION_REASON
from meltmark.bundle_rows import DESCRIPTION0_FIELD as _DESCRIPTION0
from meltmark.bundle_rows import DESCRIPTION_FIELD as _DESCRIPTION
from meltmark.bundle_rows import INSPECTED_FIELD as _INSPECTED
from meltmark.bundle_rows import INTERVAL_FIELD as _INTERVAL
from meltmark.bundle_rows import NEXT_DUE_FIELD as _NEXT_DUE
from meltmark.bundle_rows import PART_FIELD as _PART
from meltmark.bundle_rows import SHIFT_MINUTES_FIELD as _SHIFT_MINUTES
from meltmark.bundle_rows import STARTED_AT_FIELD as _STARTED_AT
from meltmark.bundle_rows import SUBMITTED_FIELD as _SUBMITTED
from meltmark.bundle_rows import SURVEYED_FIELD as _SURVEYED
from meltmark.bundle_rows import VERIFICATION_FIELD as _VERIFICATION
from meltmark.bundle_rows import Handler, coded_section, event_section
from meltmark.importing_checklists import DUST_SECTIONS, FORKLIFT_SECTIONS
from meltmark.importing_finish import (
    AIR_SECTIONS,
    BURNER_SECTIONS,
    COIL_SECTIONS,
    COOLING_SECTIONS,
    CORE_STORE_SECTIONS,
    DISPATCH_SECTIONS,
    QUENCH_SECTIONS,
    RECLAIM_SECTIONS,
    SHAKEOUT_SECTIONS,
)
from meltmark.importing_lab import (
    GATING_SECTIONS,
    MECHANICAL_SECTIONS,
    MICROSTRUCTURE_SECTIONS,
    NDT_SECTIONS,
    THERMAL_SECTIONS,
)
from meltmark.importing_plant import (
    BLAST_SECTIONS,
    COATING_SECTIONS,
    FETTLING_SECTIONS,
)
from meltmark.importing_production import CHARGE_SECTIONS, SEQUENCE_SECTIONS
from meltmark.importing_registers import PATTERN_RACK_SECTIONS

DECLARATION_SECTIONS: tuple[tuple[str, Handler], ...] = (
    coded_section(
        "material_declarations",
        "material_declaration",
        (
            _PART,
            _CUSTOMER_CODE0,
            ("part_weight_g", "int"),
            ("status", "member", specs.DECLARATION_STATUSES, "draft"),
            _SUBMITTED,
            _DECIDED,
            _DECISION_REASON,
        ),
    ),
    event_section(
        "declared_substances",
        "declared_substance",
        (
            ("declaration_id", "ref", "material_declaration", "declaration_code"),
            ("name", "text"),
            ("cas_number", "text0"),
            ("category", "member", specs.SUBSTANCE_CATEGORIES, None),
            ("mass_g", "int"),
        ),
    ),
)


LIFTING_SECTIONS: tuple[tuple[str, Handler], ...] = (
    coded_section(
        "lifting_equipment",
        "lifting_equipment",
        (
            ("kind", "member", specs.LIFTING_KINDS, None),
            _DESCRIPTION0,
            ("rated_kg", "int"),
            _INTERVAL,
            ("status", "member", specs.LIFTING_STATUSES, "in_service"),
            _NEXT_DUE,
        ),
    ),
    event_section(
        "lifting_inspections",
        "lifting_inspection",
        (
            ("equipment_id", "ref", "lifting_equipment", "equipment_code"),
            _INSPECTED,
            ("inspector", "text"),
            ("result", "member", specs.LIFTING_RESULTS, None),
            ("defects", "text0"),
        ),
    ),
)


VIBRATION_SECTIONS: tuple[tuple[str, Handler], ...] = (
    coded_section(
        "vibration_surveys",
        "vibration_survey",
        (
            ("machine_code", "text"),
            _SURVEYED,
            ("zone_b_milli", "int"),
            ("zone_c_milli", "int"),
            ("zone_d_milli", "int"),
            ("status", "member", specs.SURVEY_STATUSES, "open"),
            ("worst_zone", "opt_member", specs.VIBRATION_ZONES),
        ),
    ),
    event_section(
        "vibration_readings",
        "vibration_reading",
        (
            ("survey_id", "ref", "vibration_survey", "survey_code"),
            ("point", "text"),
            ("axis", "member", specs.MEASUREMENT_AXES, None),
            ("velocity_milli", "int"),
            ("zone", "member", specs.VIBRATION_ZONES, None),
        ),
    ),
)


OIL_SECTIONS: tuple[tuple[str, Handler], ...] = (
    coded_section(
        "oil_samples",
        "oil_sample",
        (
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
        ),
    ),
    event_section(
        "oil_metals",
        "oil_metal",
        (
            ("sample_id", "ref", "oil_sample", "sample_code"),
            ("metal", "member", specs.WEAR_METALS, None),
            ("ppm", "int"),
        ),
    ),
)


KAIZEN_SECTIONS: tuple[tuple[str, Handler], ...] = (
    coded_section(
        "kaizen_suggestions",
        "kaizen_suggestion",
        (
            ("title", "text"),
            ("area", "text0"),
            ("category", "member", specs.KAIZEN_CATEGORIES, None),
            ("proposer", "text"),
            ("submitted_on", "text"),
            ("annual_saving_cents", "int0"),
            ("status", "member", specs.KAIZEN_STATUSES, "submitted"),
            _DECIDED,
            _DECISION_REASON,
            ("implemented_on", "opt_text"),
        ),
    ),
    event_section(
        "kaizen_actions",
        "kaizen_action",
        (
            ("suggestion_id", "ref", "kaizen_suggestion", "suggestion_code"),
            _DESCRIPTION,
            ("owner", "text"),
            ("due_on", "opt_text"),
            ("done_on", "opt_text"),
        ),
    ),
)


FIVE_S_SECTIONS: tuple[tuple[str, Handler], ...] = (
    coded_section(
        "five_s_audits",
        "five_s_audit",
        (
            ("area", "text"),
            ("audited_on", "text"),
            ("auditor", "text"),
            ("target_bp", "int"),
            ("status", "member", specs.FIVE_S_STATUSES, "open"),
            ("total_score", "opt_int"),
        ),
    ),
    event_section(
        "five_s_scores",
        "five_s_score",
        (
            ("audit_id", "ref", "five_s_audit", "audit_code"),
            ("pillar", "member", specs.FIVE_S_PILLARS, None),
            ("score", "int"),
            ("findings", "text0"),
        ),
    ),
)


SILICA_SECTIONS: tuple[tuple[str, Handler], ...] = (
    coded_section(
        "silica_samples",
        "silica_sample",
        (
            ("area", "text"),
            ("task", "member", specs.SILICA_TASKS, None),
            ("worker", "text"),
            ("sampled_on", "text"),
            _SHIFT_MINUTES,
            ("limit_ug_m3", "int"),
            ("status", "member", specs.SILICA_STATUSES, "open"),
            ("twa_ug_m3", "opt_int"),
            ("verdict", "opt_member", specs.SILICA_VERDICTS),
        ),
    ),
    event_section(
        "silica_readings",
        "silica_reading",
        (
            ("sample_id", "ref", "silica_sample", "sample_code"),
            ("period_minutes", "int"),
            ("concentration_ug_m3", "int"),
            ("location", "text0"),
        ),
    ),
)


NOISE_SECTIONS: tuple[tuple[str, Handler], ...] = (
    coded_section(
        "noise_surveys",
        "noise_survey",
        (
            ("area", "text"),
            ("task", "member", specs.NOISE_TASKS, None),
            ("worker", "text"),
            _SURVEYED,
            _SHIFT_MINUTES,
            ("criterion_db", "int"),
            ("exchange_db", "int"),
            ("status", "member", specs.NOISE_STATUSES, "open"),
            ("dose_bp", "opt_int"),
            ("twa_db_milli", "opt_int"),
            ("verdict", "opt_member", specs.NOISE_VERDICTS),
        ),
    ),
    event_section(
        "noise_readings",
        "noise_reading",
        (
            ("survey_id", "ref", "noise_survey", "survey_code"),
            ("period_minutes", "int"),
            ("level_db", "int"),
            ("location", "text0"),
        ),
    ),
)


HEAT_STRESS_SECTIONS: tuple[tuple[str, Handler], ...] = (
    coded_section(
        "heat_stress_surveys",
        "heat_stress_survey",
        (
            ("area", "text"),
            ("category", "member", specs.METABOLIC_CATEGORIES, None),
            ("worker", "text"),
            _SURVEYED,
            _SHIFT_MINUTES,
            ("acclimatised", "int"),
            ("limit_wbgt_milli", "int"),
            ("status", "member", specs.HEAT_STRESS_STATUSES, "open"),
            ("avg_wbgt_milli", "opt_int"),
            ("verdict", "opt_member", specs.HEAT_STRESS_VERDICTS),
        ),
    ),
    event_section(
        "heat_stress_readings",
        "heat_stress_reading",
        (
            ("survey_id", "ref", "heat_stress_survey", "survey_code"),
            ("period_minutes", "int"),
            ("wbgt_milli", "int"),
            ("location", "text0"),
        ),
    ),
)


RESPIRATOR_SECTIONS: tuple[tuple[str, Handler], ...] = (
    coded_section(
        "respirator_fit_tests",
        "respirator_fit_test",
        (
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
            _NEXT_DUE,
        ),
    ),
    event_section(
        "respirator_fit_exercises",
        "respirator_fit_exercise",
        (
            ("test_id", "ref", "respirator_fit_test", "test_code"),
            ("exercise", "member", specs.FIT_EXERCISES, None),
            ("fit_factor", "opt_int"),
            ("result", "text0"),
        ),
    ),
)


LOTO_SECTIONS: tuple[tuple[str, Handler], ...] = (
    coded_section(
        "loto_procedures",
        "loto_procedure",
        (
            ("equipment", "text"),
            ("area", "text0"),
            ("revision", "int"),
            ("status", "member", specs.LOTO_STATUSES, "draft"),
            ("reviewed_on", "opt_text"),
            ("next_review_due_on", "opt_text"),
        ),
    ),
    event_section(
        "loto_energy_sources",
        "loto_energy_source",
        (
            ("procedure_id", "ref", "loto_procedure", "procedure_code"),
            ("energy_kind", "member", specs.LOTO_ENERGY_KINDS, None),
            ("isolation_point", "text"),
            ("lock_device", "text0"),
            _VERIFICATION,
        ),
    ),
    event_section(
        "loto_audits",
        "loto_audit",
        (
            ("procedure_id", "ref", "loto_procedure", "procedure_code"),
            ("auditor", "text"),
            ("audited_on", "text"),
            ("result", "member", specs.LOTO_AUDIT_RESULTS, None),
            ("findings", "int"),
        ),
    ),
)


HOT_WORK_SECTIONS: tuple[tuple[str, Handler], ...] = (
    coded_section(
        "hot_work_permits",
        "hot_work_permit",
        (
            ("area", "text"),
            ("location", "text0"),
            ("work_kind", "member", specs.HOT_WORK_KINDS, None),
            ("valid_on", "text"),
            ("valid_minutes", "int"),
            ("status", "member", specs.HOT_WORK_STATUSES, "issued"),
            ("fire_watch", "text0"),
            _STARTED_AT,
            ("work_ended_at", "opt_text"),
            ("watch_ended_at", "opt_text"),
        ),
    ),
    event_section(
        "hot_work_checks",
        "hot_work_check",
        (
            ("permit_id", "ref", "hot_work_permit", "permit_code"),
            ("check_kind", "member", specs.HOT_WORK_CHECKS, None),
            ("result", "member", specs.HOT_WORK_CHECK_RESULTS, None),
            ("checked_by", "text"),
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
    *COOLING_SECTIONS,
    *AIR_SECTIONS,
    *BURNER_SECTIONS,
    *QUENCH_SECTIONS,
    *BLAST_SECTIONS,
    *COIL_SECTIONS,
    *COATING_SECTIONS,
    *RECLAIM_SECTIONS,
    *CORE_STORE_SECTIONS,
    *FETTLING_SECTIONS,
    *SHAKEOUT_SECTIONS,
    *DISPATCH_SECTIONS,
    *PATTERN_RACK_SECTIONS,
)

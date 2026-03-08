"""Bundle import for core-shooter and health-surveillance
sections, restored by business code. Recorded verdicts,
results and referrals restore as recorded."""

from meltmark import specs
from meltmark.bundle_rows import ACTOR_FIELD as _ACTOR
from meltmark.bundle_rows import CODE_FIELD as _CODE
from meltmark.bundle_rows import NOTES_FIELD as _NOTES
from meltmark.bundle_rows import Handler, recorded_section

CORE_SHOOTER_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "core_shooters",
        "core_shooter",
        (
            _CODE,
            ("name", "text"),
            ("kind", "member", specs.SHOOTER_KINDS, "cold_box"),
            ("amine_limit_milli_ppm", "int0"),
            ("status", "member", specs.SHOOTER_STATUSES, "available"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "shooter_shots",
        "shooter_shot",
        (
            _CODE,
            ("shooter_id", "ref", "core_shooter", "shooter_code"),
            ("core_box", "text"),
            ("part_number", "text0"),
            ("sand_kg", "int"),
            ("amine_ml", "int0"),
            ("cure_seconds", "int0"),
            ("good_cores", "int"),
            ("scrap_cores", "int0"),
            ("shot_on", "text"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "scrubber_readings",
        "scrubber_reading",
        (
            _CODE,
            ("shooter_id", "ref", "core_shooter", "shooter_code"),
            ("read_on", "text"),
            ("amine_milli_ppm", "int"),
            ("verdict", "member", specs.SCRUBBER_VERDICTS, None),
            _NOTES,
            _ACTOR,
        ),
    ),
)

SURVEILLANCE_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "surveillance_programmes",
        "surveillance_programme",
        (
            _CODE,
            ("name", "text"),
            ("kind", "member", specs.SURVEILLANCE_KINDS, None),
            ("interval_days", "int"),
            ("status", "member", specs.SURVEILLANCE_STATUSES, "active"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "surveillance_enrolments",
        "surveillance_enrolment",
        (
            _CODE,
            ("programme_id", "ref", "surveillance_programme", "programme_code"),
            ("employee_code", "text"),
            ("enrolled_on", "text"),
            ("status", "text0"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "surveillance_tests",
        "surveillance_test",
        (
            _CODE,
            ("enrolment_id", "ref", "surveillance_enrolment", "enrolment_code"),
            ("tested_on", "text"),
            ("result", "member", specs.SURVEILLANCE_RESULTS, None),
            ("next_due_on", "opt_text"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "surveillance_referrals",
        "surveillance_referral",
        (
            _CODE,
            ("test_id", "ref", "surveillance_test", "test_code"),
            ("opened_on", "text"),
            ("due_on", "opt_text"),
            ("status", "member", specs.REFERRAL_STATUSES, "open"),
            ("closed_on", "opt_text"),
            _NOTES,
            _ACTOR,
        ),
    ),
)

CRIB_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "crib_items",
        "crib_item",
        (
            _CODE,
            ("name", "text"),
            ("kind", "member", specs.CRIB_ITEM_KINDS, "hand_tool"),
            ("location", "text0"),
            ("replacement_cents", "int0"),
            ("status", "member", specs.CRIB_ITEM_STATUSES, "available"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "crib_issues",
        "crib_issue",
        (
            _CODE,
            ("item_id", "ref", "crib_item", "item_code"),
            ("issued_to", "text"),
            ("job_ref", "text0"),
            ("issued_on", "text"),
            ("due_on", "opt_text"),
            ("returned_on", "opt_text"),
            ("condition", "opt_member", specs.CRIB_CONDITIONS),
            _NOTES,
            _ACTOR,
        ),
    ),
)

WAX_ROOM_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "wax_injectors",
        "wax_injector",
        (
            _CODE,
            ("name", "text"),
            ("temp_min_c", "int0"),
            ("temp_max_c", "int0"),
            ("status", "member", specs.INJECTOR_STATUSES, "available"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "wax_batches",
        "wax_batch",
        (
            _CODE,
            ("kind", "member", specs.WAX_KINDS, "virgin"),
            ("kg", "int"),
            ("ash_bp", "int0"),
            ("received_on", "text"),
            ("status", "member", specs.WAX_BATCH_STATUSES, "available"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "wax_injections",
        "wax_injection",
        (
            _CODE,
            ("injector_id", "ref", "wax_injector", "injector_code"),
            ("batch_id", "ref", "wax_batch", "batch_code"),
            ("part_number", "text0"),
            ("temp_c", "int"),
            ("good_patterns", "int"),
            ("scrap_patterns", "int0"),
            ("wax_kg", "int0"),
            ("injected_on", "text"),
            _NOTES,
            _ACTOR,
        ),
    ),
)

DIE_CASTING_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "die_cells",
        "die_cell",
        (
            _CODE,
            ("name", "text"),
            ("clamp_tonnes", "int0"),
            ("status", "member", specs.DIE_CELL_STATUSES, "available"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "casting_dies",
        "casting_die",
        (
            _CODE,
            ("part_number", "text0"),
            ("cavities", "int"),
            ("service_interval_shots", "int0"),
            ("shots_since_service", "int0"),
            ("status", "member", specs.DIE_STATUSES, "available"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "die_casting_runs",
        "die_casting_run",
        (
            _CODE,
            ("cell_id", "ref", "die_cell", "cell_code"),
            ("die_id", "ref", "casting_die", "die_code"),
            ("alloy_code", "text0"),
            ("shots", "int"),
            ("good_castings", "int"),
            ("scrap_castings", "int0"),
            ("cycle_seconds", "int0"),
            ("die_temp_c", "int0"),
            ("run_on", "text"),
            _NOTES,
            _ACTOR,
        ),
    ),
)

GRINDING_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "grind_wheels",
        "grind_wheel",
        (
            _CODE,
            ("kind", "member", specs.GRIND_WHEEL_KINDS, None),
            ("diameter_mm", "int"),
            ("discard_mm", "int0"),
            ("max_rpm", "int0"),
            ("status", "member", specs.GRIND_WHEEL_STATUSES, "in_stock"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "grind_events",
        "grind_event",
        (
            _CODE,
            ("wheel_id", "ref", "grind_wheel", "wheel_code"),
            ("event_kind", "text"),
            ("diameter_mm", "int0"),
            ("verdict", "text0"),
            ("machine_code", "text0"),
            ("event_on", "text"),
            _NOTES,
            _ACTOR,
        ),
    ),
)

PASS_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "site_passes",
        "site_pass",
        (
            _CODE,
            ("kind", "member", specs.PASS_KINDS, None),
            ("person_name", "text"),
            ("company", "text0"),
            ("host_code", "text0"),
            ("induction_on", "opt_text"),
            ("expires_on", "text"),
            ("status", "member", specs.PASS_STATUSES, "issued"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "pass_events",
        "pass_event",
        (
            _CODE,
            ("pass_id", "ref", "site_pass", "pass_code"),
            ("event_kind", "text"),
            ("event_on", "text"),
            _NOTES,
            _ACTOR,
        ),
    ),
)

CLIMATE_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "climate_zones",
        "climate_zone",
        (
            _CODE,
            ("name", "text"),
            ("humidity_min_bp", "int"),
            ("humidity_max_bp", "int"),
            ("temp_min_c", "int"),
            ("temp_max_c", "int"),
            ("reading_interval_days", "int"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "climate_readings",
        "climate_reading",
        (
            _CODE,
            ("zone_id", "ref", "climate_zone", "zone_code"),
            ("humidity_bp", "int"),
            ("temp_c", "int"),
            ("verdict", "member", specs.CLIMATE_VERDICTS, None),
            ("read_on", "text"),
            _NOTES,
            _ACTOR,
        ),
    ),
)

BRICK_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "brick_batches",
        "brick_batch",
        (
            _CODE,
            ("kind", "member", specs.BRICK_KINDS, None),
            ("shape", "text0"),
            ("quantity", "int"),
            ("reorder_level", "int0"),
            ("received_on", "text"),
            ("dried_on", "opt_text"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "brick_issues",
        "brick_issue",
        (
            _CODE,
            ("batch_id", "ref", "brick_batch", "batch_code"),
            ("quantity", "int"),
            ("job_code", "text0"),
            ("issued_on", "text"),
            _NOTES,
            _ACTOR,
        ),
    ),
)

BOOTH_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "paint_booths",
        "paint_booth",
        (
            _CODE,
            ("name", "text"),
            ("design_velocity_milli", "int"),
            ("max_pressure_pa", "int"),
            ("status", "member", specs.BOOTH_STATUSES, "running"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "booth_readings",
        "booth_reading",
        (
            _CODE,
            ("booth_id", "ref", "paint_booth", "booth_code"),
            ("velocity_milli", "int"),
            ("pressure_pa", "int"),
            ("verdict", "member", specs.BOOTH_VERDICTS, None),
            ("read_on", "text"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "booth_filter_changes",
        "booth_filter_change",
        (
            _CODE,
            ("booth_id", "ref", "paint_booth", "booth_code"),
            ("filter_kind", "text0"),
            ("cost_cents", "int0"),
            ("changed_on", "text"),
            _NOTES,
            _ACTOR,
        ),
    ),
)

EXTINGUISHER_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "extinguishers",
        "extinguisher",
        (
            _CODE,
            ("location", "text"),
            ("kind", "member", specs.EXTINGUISHER_KINDS, None),
            ("nominal_weight_g", "int"),
            ("manufactured_on", "text"),
            ("status", "member", specs.EXTINGUISHER_STATUSES, "in_service"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "extinguisher_checks",
        "extinguisher_check",
        (
            _CODE,
            ("extinguisher_id", "ref", "extinguisher", "extinguisher_code"),
            ("weight_g", "int"),
            ("pressure_ok", "int"),
            ("pin_sealed", "int"),
            ("verdict", "member", specs.EXTINGUISHER_VERDICTS, None),
            ("checked_on", "text"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "extinguisher_services",
        "extinguisher_service",
        (
            _CODE,
            ("extinguisher_id", "ref", "extinguisher", "extinguisher_code"),
            ("service_kind", "member", specs.EXTINGUISHER_SERVICES, None),
            ("cost_cents", "int0"),
            ("serviced_on", "text"),
            _NOTES,
            _ACTOR,
        ),
    ),
)

STEAM_TRAP_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "steam_traps",
        "steam_trap",
        (
            _CODE,
            ("location", "text"),
            ("kind", "member", specs.TRAP_KINDS, None),
            ("orifice_mm", "int"),
            ("pressure_kpa", "int"),
            ("status", "member", specs.TRAP_STATUSES, "in_service"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "trap_surveys",
        "trap_survey",
        (
            _CODE,
            ("trap_id", "ref", "steam_trap", "trap_code"),
            ("condition", "member", specs.TRAP_CONDITIONS, None),
            ("steam_loss_milli_kg_h", "int0"),
            ("surveyed_on", "text"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "trap_repairs",
        "trap_repair",
        (
            _CODE,
            ("trap_id", "ref", "steam_trap", "trap_code"),
            ("cost_cents", "int0"),
            ("repaired_on", "text"),
            _NOTES,
            _ACTOR,
        ),
    ),
)

VESSEL_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "pressure_vessels",
        "pressure_vessel",
        (
            _CODE,
            ("location", "text"),
            ("kind", "member", specs.VESSEL_KINDS, None),
            ("design_pressure_kpa", "int"),
            ("nominal_thickness_milli_mm", "int"),
            ("minimum_thickness_milli_mm", "int"),
            ("commissioned_on", "text"),
            ("status", "member", specs.VESSEL_STATUSES, "in_service"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "vessel_readings",
        "vessel_reading",
        (
            _CODE,
            ("vessel_id", "ref", "pressure_vessel", "vessel_code"),
            ("point", "text0"),
            ("thickness_milli_mm", "int"),
            ("measured_on", "text"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "vessel_examinations",
        "vessel_examination",
        (
            _CODE,
            ("vessel_id", "ref", "pressure_vessel", "vessel_code"),
            ("examination_kind", "member", specs.EXAMINATION_KINDS, None),
            ("result", "member", specs.EXAMINATION_RESULTS, None),
            ("cost_cents", "int0"),
            ("examined_on", "text"),
            _NOTES,
            _ACTOR,
        ),
    ),
)

THERMOGRAPHY_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "thermography_surveys",
        "thermography_survey",
        (
            _CODE,
            ("asset_code", "text"),
            ("asset_kind", "member", specs.THERMOGRAPHY_ASSETS, None),
            ("ambient_tenth_c", "int"),
            ("surveyed_on", "text"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "thermography_hotspots",
        "thermography_hotspot",
        (
            _CODE,
            ("survey_id", "ref", "thermography_survey", "survey_code"),
            ("point", "text"),
            ("temperature_tenth_c", "int"),
            ("reference_tenth_c", "int"),
            ("load_bp", "int"),
            ("severity", "member", specs.HOTSPOT_SEVERITIES, None),
            ("resolved_on", "opt_text"),
            _NOTES,
            _ACTOR,
        ),
    ),
)

BLADE_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "saw_blades",
        "saw_blade",
        (
            _CODE,
            ("kind", "member", specs.BLADE_KINDS, None),
            ("diameter_mm", "int"),
            ("teeth", "int0"),
            ("rated_cuts", "int"),
            ("cost_cents", "int0"),
            ("status", "member", specs.BLADE_STATUSES, "spare"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "blade_cuts",
        "blade_cuts",
        (
            _CODE,
            ("blade_id", "ref", "saw_blade", "blade_code"),
            ("part_code", "text"),
            ("cuts", "int"),
            ("material", "text0"),
            ("cut_on", "text"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "blade_events",
        "blade_event",
        (
            _CODE,
            ("blade_id", "ref", "saw_blade", "blade_code"),
            ("event", "member", specs.BLADE_EVENTS, None),
            ("cost_cents", "int0"),
            ("event_on", "text"),
            _NOTES,
            _ACTOR,
        ),
    ),
)

FLASK_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "moulding_flasks",
        "moulding_flask",
        (
            _CODE,
            ("material", "member", specs.FLASK_MATERIALS, None),
            ("length_mm", "int"),
            ("width_mm", "int"),
            ("depth_mm", "int"),
            ("rated_uses", "int"),
            ("cost_cents", "int0"),
            ("status", "member", specs.FLASK_STATUSES, "spare"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "flask_uses",
        "flask_uses",
        (
            _CODE,
            ("flask_id", "ref", "moulding_flask", "flask_code"),
            ("mould_code", "text"),
            ("uses", "int"),
            ("used_on", "text"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "flask_events",
        "flask_event",
        (
            _CODE,
            ("flask_id", "ref", "moulding_flask", "flask_code"),
            ("event", "member", specs.FLASK_EVENTS, None),
            ("cost_cents", "int0"),
            ("event_on", "text"),
            _NOTES,
            _ACTOR,
        ),
    ),
)

FILTER_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "ceramic_filters",
        "ceramic_filter",
        (
            _CODE,
            ("material", "member", specs.FILTER_MATERIALS, None),
            ("pore_ppi", "int"),
            ("size_mm", "int"),
            ("batch", "text0"),
            ("cost_cents", "int0"),
            ("status", "member", specs.FILTER_STATUSES, "in_stock"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "filter_uses",
        "filter_use",
        (
            _CODE,
            ("filter_id", "ref", "ceramic_filter", "filter_code"),
            ("heat_code", "text"),
            ("metal_kg", "int"),
            ("verdict", "member", specs.FILTER_VERDICTS, None),
            ("used_on", "text"),
            _NOTES,
            _ACTOR,
        ),
    ),
)

PPE_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "ppe_items",
        "ppe_item",
        (
            _CODE,
            ("kind", "member", specs.PPE_KINDS, None),
            ("size", "text0"),
            ("replacement_days", "int"),
            ("cost_cents", "int0"),
            ("status", "member", specs.PPE_STATUSES, "in_stock"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "ppe_issues",
        "ppe_issue",
        (
            _CODE,
            ("item_id", "ref", "ppe_item", "item_code"),
            ("employee_code", "text"),
            ("issued_on", "text"),
            ("returned_on", "opt_text"),
            ("condition", "member", specs.PPE_CONDITIONS, "good"),
            _NOTES,
            _ACTOR,
        ),
    ),
)

SLING_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "lifting_slings",
        "lifting_sling",
        (
            _CODE,
            ("kind", "member", specs.SLING_KINDS, None),
            ("rated_kg", "int"),
            ("legs", "int"),
            ("exam_interval_days", "int"),
            ("cost_cents", "int0"),
            ("status", "member", specs.SLING_STATUSES, "in_service"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "sling_exams",
        "sling_exam",
        (
            _CODE,
            ("sling_id", "ref", "lifting_sling", "sling_code"),
            ("result", "member", specs.SLING_RESULTS, None),
            ("examined_on", "text"),
            _NOTES,
            _ACTOR,
        ),
    ),
)

TIP_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "thermocouple_tips",
        "thermocouple_tip",
        (
            _CODE,
            ("tip_type", "member", specs.TIP_TYPES, None),
            ("batch", "text0"),
            ("cost_cents", "int0"),
            ("status", "member", specs.TIP_STATUSES, "in_stock"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "tip_readings",
        "tip_reading",
        (
            _CODE,
            ("tip_id", "ref", "thermocouple_tip", "tip_code"),
            ("heat_code", "text"),
            ("reading_c", "int"),
            ("verdict", "member", specs.TIP_VERDICTS, None),
            ("read_on", "text"),
            _NOTES,
            _ACTOR,
        ),
    ),
)

ROD_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "stopper_rods",
        "stopper_rod",
        (
            _CODE,
            ("material", "member", specs.ROD_MATERIALS, None),
            ("rated_heats", "int"),
            ("cost_cents", "int0"),
            ("status", "member", specs.ROD_STATUSES, "in_stock"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "rod_heats",
        "rod_heat",
        (
            _CODE,
            ("rod_id", "ref", "stopper_rod", "rod_code"),
            ("heat_code", "text"),
            ("verdict", "member", specs.ROD_VERDICTS, None),
            ("used_on", "text"),
            _NOTES,
            _ACTOR,
        ),
    ),
)

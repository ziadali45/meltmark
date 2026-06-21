"""Bundle import for core-shooter and health-surveillance
sections, restored by business code. Recorded verdicts,
results and referrals restore as recorded."""

from meltmark import specs
from meltmark.bundle_rows import ALLOY_CODE0_FIELD as _ALLOY_CODE0
from meltmark.bundle_rows import CLOSED_FIELD as _CLOSED
from meltmark.bundle_rows import INTERVAL_FIELD as _INTERVAL
from meltmark.bundle_rows import NEXT_DUE_FIELD as _NEXT_DUE
from meltmark.bundle_rows import PART0_FIELD as _PART0
from meltmark.bundle_rows import RECEIVED_FIELD as _RECEIVED
from meltmark.bundle_rows import SURVEYED_FIELD as _SURVEYED
from meltmark.bundle_rows import Handler, coded_section

CORE_SHOOTER_SECTIONS: tuple[tuple[str, Handler], ...] = (
    coded_section(
        "core_shooters",
        "core_shooter",
        (
            ("name", "text"),
            ("kind", "member", specs.SHOOTER_KINDS, "cold_box"),
            ("amine_limit_milli_ppm", "int0"),
            ("status", "member", specs.SHOOTER_STATUSES, "available"),
        ),
    ),
    coded_section(
        "shooter_shots",
        "shooter_shot",
        (
            ("shooter_id", "ref", "core_shooter", "shooter_code"),
            ("core_box", "text"),
            _PART0,
            ("sand_kg", "int"),
            ("amine_ml", "int0"),
            ("cure_seconds", "int0"),
            ("good_cores", "int"),
            ("scrap_cores", "int0"),
            ("shot_on", "text"),
        ),
    ),
    coded_section(
        "scrubber_readings",
        "scrubber_reading",
        (
            ("shooter_id", "ref", "core_shooter", "shooter_code"),
            ("read_on", "text"),
            ("amine_milli_ppm", "int"),
            ("verdict", "member", specs.SCRUBBER_VERDICTS, None),
        ),
    ),
)

SURVEILLANCE_SECTIONS: tuple[tuple[str, Handler], ...] = (
    coded_section(
        "surveillance_programmes",
        "surveillance_programme",
        (
            ("name", "text"),
            ("kind", "member", specs.SURVEILLANCE_KINDS, None),
            _INTERVAL,
            ("status", "member", specs.SURVEILLANCE_STATUSES, "active"),
        ),
    ),
    coded_section(
        "surveillance_enrolments",
        "surveillance_enrolment",
        (
            ("programme_id", "ref", "surveillance_programme", "programme_code"),
            ("employee_code", "text"),
            ("enrolled_on", "text"),
            ("status", "text0"),
        ),
    ),
    coded_section(
        "surveillance_tests",
        "surveillance_test",
        (
            ("enrolment_id", "ref", "surveillance_enrolment", "enrolment_code"),
            ("tested_on", "text"),
            ("result", "member", specs.SURVEILLANCE_RESULTS, None),
            _NEXT_DUE,
        ),
    ),
    coded_section(
        "surveillance_referrals",
        "surveillance_referral",
        (
            ("test_id", "ref", "surveillance_test", "test_code"),
            ("opened_on", "text"),
            ("due_on", "opt_text"),
            ("status", "member", specs.REFERRAL_STATUSES, "open"),
            _CLOSED,
        ),
    ),
)

CRIB_SECTIONS: tuple[tuple[str, Handler], ...] = (
    coded_section(
        "crib_items",
        "crib_item",
        (
            ("name", "text"),
            ("kind", "member", specs.CRIB_ITEM_KINDS, "hand_tool"),
            ("location", "text0"),
            ("replacement_cents", "int0"),
            ("status", "member", specs.CRIB_ITEM_STATUSES, "available"),
        ),
    ),
    coded_section(
        "crib_issues",
        "crib_issue",
        (
            ("item_id", "ref", "crib_item", "item_code"),
            ("issued_to", "text"),
            ("job_ref", "text0"),
            ("issued_on", "text"),
            ("due_on", "opt_text"),
            ("returned_on", "opt_text"),
            ("condition", "opt_member", specs.CRIB_CONDITIONS),
        ),
    ),
)

WAX_ROOM_SECTIONS: tuple[tuple[str, Handler], ...] = (
    coded_section(
        "wax_injectors",
        "wax_injector",
        (
            ("name", "text"),
            ("temp_min_c", "int0"),
            ("temp_max_c", "int0"),
            ("status", "member", specs.INJECTOR_STATUSES, "available"),
        ),
    ),
    coded_section(
        "wax_batches",
        "wax_batch",
        (
            ("kind", "member", specs.WAX_KINDS, "virgin"),
            ("kg", "int"),
            ("ash_bp", "int0"),
            _RECEIVED,
            ("status", "member", specs.WAX_BATCH_STATUSES, "available"),
        ),
    ),
    coded_section(
        "wax_injections",
        "wax_injection",
        (
            ("injector_id", "ref", "wax_injector", "injector_code"),
            ("batch_id", "ref", "wax_batch", "batch_code"),
            _PART0,
            ("temp_c", "int"),
            ("good_patterns", "int"),
            ("scrap_patterns", "int0"),
            ("wax_kg", "int0"),
            ("injected_on", "text"),
        ),
    ),
)

DIE_CASTING_SECTIONS: tuple[tuple[str, Handler], ...] = (
    coded_section(
        "die_cells",
        "die_cell",
        (
            ("name", "text"),
            ("clamp_tonnes", "int0"),
            ("status", "member", specs.DIE_CELL_STATUSES, "available"),
        ),
    ),
    coded_section(
        "casting_dies",
        "casting_die",
        (
            _PART0,
            ("cavities", "int"),
            ("service_interval_shots", "int0"),
            ("shots_since_service", "int0"),
            ("status", "member", specs.DIE_STATUSES, "available"),
        ),
    ),
    coded_section(
        "die_casting_runs",
        "die_casting_run",
        (
            ("cell_id", "ref", "die_cell", "cell_code"),
            ("die_id", "ref", "casting_die", "die_code"),
            _ALLOY_CODE0,
            ("shots", "int"),
            ("good_castings", "int"),
            ("scrap_castings", "int0"),
            ("cycle_seconds", "int0"),
            ("die_temp_c", "int0"),
            ("run_on", "text"),
        ),
    ),
)

GRINDING_SECTIONS: tuple[tuple[str, Handler], ...] = (
    coded_section(
        "grind_wheels",
        "grind_wheel",
        (
            ("kind", "member", specs.GRIND_WHEEL_KINDS, None),
            ("diameter_mm", "int"),
            ("discard_mm", "int0"),
            ("max_rpm", "int0"),
            ("status", "member", specs.GRIND_WHEEL_STATUSES, "in_stock"),
        ),
    ),
    coded_section(
        "grind_events",
        "grind_event",
        (
            ("wheel_id", "ref", "grind_wheel", "wheel_code"),
            ("event_kind", "text"),
            ("diameter_mm", "int0"),
            ("verdict", "text0"),
            ("machine_code", "text0"),
            ("event_on", "text"),
        ),
    ),
)

PASS_SECTIONS: tuple[tuple[str, Handler], ...] = (
    coded_section(
        "site_passes",
        "site_pass",
        (
            ("kind", "member", specs.PASS_KINDS, None),
            ("person_name", "text"),
            ("company", "text0"),
            ("host_code", "text0"),
            ("induction_on", "opt_text"),
            ("expires_on", "text"),
            ("status", "member", specs.PASS_STATUSES, "issued"),
        ),
    ),
    coded_section(
        "pass_events",
        "pass_event",
        (
            ("pass_id", "ref", "site_pass", "pass_code"),
            ("event_kind", "text"),
            ("event_on", "text"),
        ),
    ),
)

CLIMATE_SECTIONS: tuple[tuple[str, Handler], ...] = (
    coded_section(
        "climate_zones",
        "climate_zone",
        (
            ("name", "text"),
            ("humidity_min_bp", "int"),
            ("humidity_max_bp", "int"),
            ("temp_min_c", "int"),
            ("temp_max_c", "int"),
            ("reading_interval_days", "int"),
        ),
    ),
    coded_section(
        "climate_readings",
        "climate_reading",
        (
            ("zone_id", "ref", "climate_zone", "zone_code"),
            ("humidity_bp", "int"),
            ("temp_c", "int"),
            ("verdict", "member", specs.CLIMATE_VERDICTS, None),
            ("read_on", "text"),
        ),
    ),
)

BRICK_SECTIONS: tuple[tuple[str, Handler], ...] = (
    coded_section(
        "brick_batches",
        "brick_batch",
        (
            ("kind", "member", specs.BRICK_KINDS, None),
            ("shape", "text0"),
            ("quantity", "int"),
            ("reorder_level", "int0"),
            _RECEIVED,
            ("dried_on", "opt_text"),
        ),
    ),
    coded_section(
        "brick_issues",
        "brick_issue",
        (
            ("batch_id", "ref", "brick_batch", "batch_code"),
            ("quantity", "int"),
            ("job_code", "text0"),
            ("issued_on", "text"),
        ),
    ),
)

BOOTH_SECTIONS: tuple[tuple[str, Handler], ...] = (
    coded_section(
        "paint_booths",
        "paint_booth",
        (
            ("name", "text"),
            ("design_velocity_milli", "int"),
            ("max_pressure_pa", "int"),
            ("status", "member", specs.BOOTH_STATUSES, "running"),
        ),
    ),
    coded_section(
        "booth_readings",
        "booth_reading",
        (
            ("booth_id", "ref", "paint_booth", "booth_code"),
            ("velocity_milli", "int"),
            ("pressure_pa", "int"),
            ("verdict", "member", specs.BOOTH_VERDICTS, None),
            ("read_on", "text"),
        ),
    ),
    coded_section(
        "booth_filter_changes",
        "booth_filter_change",
        (
            ("booth_id", "ref", "paint_booth", "booth_code"),
            ("filter_kind", "text0"),
            ("cost_cents", "int0"),
            ("changed_on", "text"),
        ),
    ),
)

EXTINGUISHER_SECTIONS: tuple[tuple[str, Handler], ...] = (
    coded_section(
        "extinguishers",
        "extinguisher",
        (
            ("location", "text"),
            ("kind", "member", specs.EXTINGUISHER_KINDS, None),
            ("nominal_weight_g", "int"),
            ("manufactured_on", "text"),
            ("status", "member", specs.EXTINGUISHER_STATUSES, "in_service"),
        ),
    ),
    coded_section(
        "extinguisher_checks",
        "extinguisher_check",
        (
            ("extinguisher_id", "ref", "extinguisher", "extinguisher_code"),
            ("weight_g", "int"),
            ("pressure_ok", "int"),
            ("pin_sealed", "int"),
            ("verdict", "member", specs.EXTINGUISHER_VERDICTS, None),
            ("checked_on", "text"),
        ),
    ),
    coded_section(
        "extinguisher_services",
        "extinguisher_service",
        (
            ("extinguisher_id", "ref", "extinguisher", "extinguisher_code"),
            ("service_kind", "member", specs.EXTINGUISHER_SERVICES, None),
            ("cost_cents", "int0"),
            ("serviced_on", "text"),
        ),
    ),
)

STEAM_TRAP_SECTIONS: tuple[tuple[str, Handler], ...] = (
    coded_section(
        "steam_traps",
        "steam_trap",
        (
            ("location", "text"),
            ("kind", "member", specs.TRAP_KINDS, None),
            ("orifice_mm", "int"),
            ("pressure_kpa", "int"),
            ("status", "member", specs.TRAP_STATUSES, "in_service"),
        ),
    ),
    coded_section(
        "trap_surveys",
        "trap_survey",
        (
            ("trap_id", "ref", "steam_trap", "trap_code"),
            ("condition", "member", specs.TRAP_CONDITIONS, None),
            ("steam_loss_milli_kg_h", "int0"),
            _SURVEYED,
        ),
    ),
    coded_section(
        "trap_repairs",
        "trap_repair",
        (
            ("trap_id", "ref", "steam_trap", "trap_code"),
            ("cost_cents", "int0"),
            ("repaired_on", "text"),
        ),
    ),
)

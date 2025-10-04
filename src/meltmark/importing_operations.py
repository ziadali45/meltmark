"""Bundle import for inventory, energy, maintenance and audit sections.

Recorded rows are restored without re-applying their effects: a lot's
remaining mass already reflects its consumptions, an asset's status already
reflects its work orders, and imported audit rows are appended — the
existing audit trail is never wiped or rewritten."""

from meltmark import specs
from meltmark.bundle_rows import (
    ACTOR_FIELD,
    ASSET_FIELDS,
    CODE_FIELD,
    HEAT_FIELD,
    NOTES_FIELD,
    OPT_HEAT_FIELD,
    Handler,
    recorded_handler,
    recorded_section,
)
from meltmark.bundle_rows import ACTOR_FIELD as _ACTOR
from meltmark.bundle_rows import CODE_FIELD as _CODE

MATERIAL_LOT_SECTIONS: tuple[tuple[str, Handler], ...] = (
    (
        "material_lots",
        recorded_handler(
            "material_lots",
            "material_lot",
            (
                CODE_FIELD,
                ("kind", "member", specs.MATERIAL_KINDS, None),
                ("supplier", "text"),
                ("grade", "text0"),
                ("alloy_id", "opt_ref", "alloy", "alloy_code"),
                ("received_g", "int"),
                ("remaining_g", "int"),
                ("cost_cents_per_kg", "int0"),
                ("reorder_g", "int0"),
                ("received_at", "text"),
                ("supplier_id", "opt_ref", "supplier", "supplier_code"),
                ("cert_ref", "text0"),
            ),
            nested_specs=(
                (
                    "chemistry",
                    "material_chemistry",
                    "lot_id",
                    (("element", "element"), ("bp", "int")),
                ),
            ),
        ),
    ),
)

OPERATION_SECTIONS: tuple[tuple[str, Handler], ...] = (
    (
        "material_consumptions",
        recorded_handler(
            "material_consumptions",
            "material_consumption",
            (
                ("lot_id", "ref", "material_lot", "lot_code"),
                HEAT_FIELD,
                ("mass_g", "int"),
                ("mode", "member", specs.CONSUMPTION_MODES, "fifo"),
            ),
            audit_field="lot_code",
        ),
    ),
    (
        "material_adjustments",
        recorded_handler(
            "material_adjustments",
            "material_adjustment",
            (
                ("lot_id", "ref", "material_lot", "lot_code"),
                ("delta_g", "int"),
                ("reason", "text"),
                ACTOR_FIELD,
            ),
            audit_field="lot_code",
        ),
    ),
    (
        "meter_readings",
        recorded_handler(
            "meter_readings",
            "meter_reading",
            (
                *ASSET_FIELDS,
                ("reading_milli_kwh", "int"),
                ("recorded_at", "text"),
                ACTOR_FIELD,
            ),
            audit_field="asset_code",
        ),
    ),
    (
        "energy_entries",
        recorded_handler(
            "energy_entries",
            "energy_entry",
            (
                ("source_kind", "member", specs.ENERGY_SOURCES, None),
                OPT_HEAT_FIELD,
                ("cycle_id", "opt_ref", "treatment_cycle", "cycle_code"),
                *ASSET_FIELDS,
                ("milli_kwh", "int"),
                ("price_cents_per_kwh", "int0"),
                ("recorded_at", "text"),
            ),
            audit_field="asset_code",
        ),
    ),
    (
        "maintenance_plans",
        recorded_handler(
            "maintenance_plans",
            "maintenance_plan",
            (
                CODE_FIELD,
                *ASSET_FIELDS,
                ("title", "text"),
                ("interval_days", "opt_int"),
                ("interval_heats", "opt_int"),
                ("lining_threshold", "opt_int"),
                ("baseline_heats", "int0"),
                ("last_done_at", "opt_text"),
                ("next_due_at", "opt_text"),
                ("status", "member", specs.PLAN_STATUSES, "active"),
            ),
        ),
    ),
    (
        "work_orders",
        recorded_handler(
            "work_orders",
            "work_order",
            (
                CODE_FIELD,
                ("plan_id", "opt_ref", "maintenance_plan", "plan_code"),
                *ASSET_FIELDS,
                ("kind", "member", specs.WORK_ORDER_KINDS, None),
                ("title", "text"),
                ("status", "member", specs.WORK_ORDER_STATUSES, "open"),
                ("due_at", "opt_text"),
                ("started_at", "opt_text"),
                ("completed_at", "opt_text"),
                ("downtime_minutes", "opt_int"),
                NOTES_FIELD,
            ),
        ),
    ),
    (
        "relining_records",
        recorded_handler(
            "relining_records",
            "relining_record",
            (
                ("work_order_id", "ref", "work_order", "work_order_code"),
                *ASSET_FIELDS,
                ("previous_heats", "int"),
                ("lining_limit", "opt_int"),
                ("completed_at", "text"),
                ACTOR_FIELD,
            ),
            audit_field="asset_code",
            created=False,
        ),
    ),
    (
        "audit",
        recorded_handler(
            "audit",
            "audit_entry",
            (
                ACTOR_FIELD,
                ("action", "text"),
                ("entity", "text"),
                ("entity_code", "text"),
                ("detail", "text0"),
            ),
            audit_field="",
        ),
    ),
)

# Shift records and downtime behind the OEE numbers, and the
# layered process audit schedules, questions and completions.
OEE_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "shift_records",
        "shift_record",
        (
            _CODE,
            ("asset_code", "text"),
            ("shift_on", "text"),
            ("planned_minutes", "int"),
            ("ideal_cycle_seconds", "int"),
            ("total_count", "int0"),
            ("good_count", "int0"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "downtime_events",
        "downtime_event",
        (
            _CODE,
            ("asset_code", "text"),
            ("category", "member", specs.DOWNTIME_CATEGORIES, None),
            ("reason", "member", specs.DOWNTIME_REASONS, None),
            ("started_at", "text"),
            ("ended_at", "opt_text"),
            ("minutes", "int0"),
            ("note", "text0"),
            _ACTOR,
        ),
    ),
)

LPA_SCHEDULING_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "lpa_schedules",
        "lpa_schedule",
        (
            _CODE,
            ("layer", "member", specs.LPA_LAYERS, None),
            ("area", "member", specs.AUDIT_AREAS, None),
            ("frequency_days", "int"),
            ("auditor_role", "text0"),
            ("next_due_on", "text"),
            ("last_completed_on", "opt_text"),
            ("active", "int"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "lpa_questions",
        "lpa_question",
        (
            _CODE,
            ("layer", "member", specs.LPA_LAYERS, None),
            ("area", "text0"),
            ("question", "text"),
            ("active", "int"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "lpa_completions",
        "lpa_completion",
        (
            _CODE,
            ("schedule_id", "ref", "lpa_schedule", "schedule_code"),
            ("check_code", "text0"),
            ("completed_on", "text"),
            ("due_on", "text"),
            ("on_time", "int"),
            _ACTOR,
        ),
    ),
)

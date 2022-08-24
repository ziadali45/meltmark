"""Bundle import for inventory, energy, maintenance and audit sections.

Recorded rows are restored without re-applying their effects: a lot's
remaining mass already reflects its consumptions, an asset's status already
reflects its work orders, and imported audit rows are appended — the
existing audit trail is never wiped or rewritten."""

from meltmark import specs
from meltmark.bundle_rows import Handler, recorded_handler

MATERIAL_LOT_SECTIONS: tuple[tuple[str, Handler], ...] = (
    (
        "material_lots",
        recorded_handler(
            "material_lots",
            "material_lot",
            (
                ("code", "text"),
                ("kind", "member", specs.MATERIAL_KINDS, None),
                ("supplier", "text"),
                ("grade", "text0"),
                ("alloy_id", "opt_ref", "alloy", "alloy_code"),
                ("received_g", "int"),
                ("remaining_g", "int"),
                ("cost_cents_per_kg", "int0"),
                ("reorder_g", "int0"),
                ("received_at", "text"),
                ("created_at", "created"),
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
                ("heat_id", "ref", "heat", "heat_code"),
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
                ("actor", "text"),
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
                ("asset_kind", "member", specs.ASSET_KINDS, None),
                ("asset_code", "text"),
                ("reading_milli_kwh", "int"),
                ("recorded_at", "text"),
                ("actor", "text"),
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
                ("heat_id", "opt_ref", "heat", "heat_code"),
                ("cycle_id", "opt_ref", "treatment_cycle", "cycle_code"),
                ("asset_kind", "member", specs.ASSET_KINDS, None),
                ("asset_code", "text"),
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
                ("code", "text"),
                ("asset_kind", "member", specs.ASSET_KINDS, None),
                ("asset_code", "text"),
                ("title", "text"),
                ("interval_days", "opt_int"),
                ("interval_heats", "opt_int"),
                ("lining_threshold", "opt_int"),
                ("baseline_heats", "int0"),
                ("last_done_at", "opt_text"),
                ("next_due_at", "opt_text"),
                ("status", "member", specs.PLAN_STATUSES, "active"),
                ("created_at", "created"),
            ),
        ),
    ),
    (
        "work_orders",
        recorded_handler(
            "work_orders",
            "work_order",
            (
                ("code", "text"),
                ("plan_id", "opt_ref", "maintenance_plan", "plan_code"),
                ("asset_kind", "member", specs.ASSET_KINDS, None),
                ("asset_code", "text"),
                ("kind", "member", specs.WORK_ORDER_KINDS, None),
                ("title", "text"),
                ("status", "member", specs.WORK_ORDER_STATUSES, "open"),
                ("due_at", "opt_text"),
                ("started_at", "opt_text"),
                ("completed_at", "opt_text"),
                ("downtime_minutes", "opt_int"),
                ("notes", "text0"),
                ("created_at", "created"),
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
                ("asset_kind", "member", specs.ASSET_KINDS, None),
                ("asset_code", "text"),
                ("previous_heats", "int"),
                ("lining_limit", "opt_int"),
                ("completed_at", "text"),
                ("actor", "text"),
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
                ("actor", "text"),
                ("action", "text"),
                ("entity", "text"),
                ("entity_code", "text"),
                ("detail", "text0"),
                ("created_at", "created"),
            ),
            audit_field="",
        ),
    ),
)

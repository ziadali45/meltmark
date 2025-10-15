"""Bundle import for production and quality entities.

Each section declares its recorded fields; bundle_rows.recorded_handler
restores them. Recorded state is restored as recorded (status, timestamps,
lining wear) with vocabulary and references validated loudly per row:
re-running domain transitions would reject valid history, such as a poured
mold whose order has since completed."""

from typing import Any

from meltmark import specs
from meltmark.bundle_rows import (
    ACTOR_FIELD,
    CODE_FIELD,
    HEAT_FIELD,
    OPT_HEAT_FIELD,
    PART_FIELD,
    Handler,
    insert_recorded,
    member,
    nested,
    opt_int,
    opt_text,
    recorded_handler,
    recorded_section,
    resolve,
    row,
    text,
)
from meltmark.bundle_rows import ACTOR_FIELD as _ACTOR
from meltmark.bundle_rows import CODE_FIELD as _CODE
from meltmark.bundle_rows import NOTES_FIELD as _NOTES
from meltmark.errors import NotFoundError
from meltmark.store import Store, utc_now


def _inspection(store: Store, actor: str, raw: Any, index: int) -> None:
    """Inspections stay hand-written: a result names its plan check, which
    must be resolved inside the inspection's own plan, not globally."""
    data = row(
        raw,
        "inspections",
        index,
        {
            "code",
            "lot_code",
            "plan_code",
            "status",
            "decision_reason",
            "created_at",
            "decided_at",
            "decided_by",
            "results",
        },
    )
    code = text(data, "code")
    plan_id = resolve(store, "inspection_plan", text(data, "plan_code"))
    inspection_id = insert_recorded(
        store,
        "inspection",
        {
            "code": code,
            "lot_id": resolve(store, "lot", text(data, "lot_code")),
            "plan_id": plan_id,
            "status": member(data, "status", specs.INSPECTION_STATUSES, "open"),
            "decision_reason": opt_text(data, "decision_reason"),
            "created_at": opt_text(data, "created_at") or utc_now(),
            "decided_at": opt_text(data, "decided_at"),
            "decided_by": opt_text(data, "decided_by"),
        },
        code,
    )
    for j, item in enumerate(nested(data, "results", "inspections", index)):
        entry = row(
            item,
            f"inspections[{index}].results",
            j,
            {"check_name", "measured_value", "verdict", "note", "recorded_by", "created_at"},
        )
        check = store.one(
            "SELECT id FROM plan_checks WHERE plan_id = ? AND name = ?",
            (plan_id, text(entry, "check_name")),
        )
        if check is None:
            raise NotFoundError(f"plan check not found: {entry['check_name']}")
        insert_recorded(
            store,
            "inspection_result",
            {
                "inspection_id": inspection_id,
                "check_id": int(check["id"]),
                "measured_value": opt_int(entry, "measured_value"),
                "verdict": specs.check_member(
                    text(entry, "verdict"), specs.RESULT_VERDICTS, "verdict"
                ),
                "note": opt_text(entry, "note"),
                "recorded_by": text(entry, "recorded_by"),
                "created_at": opt_text(entry, "created_at") or utc_now(),
            },
        )
    store.audit(actor, "import", "inspection", code)


PRODUCTION_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "ladles",
        "ladle",
        (
            CODE_FIELD,
            ("name", "text"),
            ("capacity_g", "int"),
            ("status", "member", specs.LADLE_STATUSES, "available"),
            ("lining_heats", "int0"),
            ("lining_limit", "opt_int"),
            ("preheat_temp_c", "opt_int"),
            ("last_preheat_at", "opt_text"),
        ),
    ),
    recorded_section(
        "molds",
        "mold",
        (
            CODE_FIELD,
            ("order_id", "ref", "order", "order_code"),
            ("pattern_id", "opt_ref", "tooling", "pattern_code"),
            ("alloy_id", "ref", "alloy", "alloy_code"),
            ("cavities", "int"),
            ("casting_g", "int"),
            ("gating_g", "int0"),
            ("riser_g", "int0"),
            ("status", "member", specs.MOLD_STATUSES, "prepared"),
            OPT_HEAT_FIELD,
            ("poured_g", "opt_int"),
            ("poured_at", "opt_text"),
            ("shakeout_at", "opt_text"),
        ),
    ),
    recorded_section(
        "cores",
        "core",
        (
            CODE_FIELD,
            ("mold_id", "ref", "mold", "mold_code"),
            ("core_box_id", "opt_ref", "tooling", "core_box_code"),
            ("quantity", "int"),
            ("sand_g", "int"),
            ("binder_g", "int"),
            ("binder_kind", "member", specs.BINDER_KINDS, None),
            ("status", "member", specs.CORE_STATUSES, "made"),
        ),
    ),
    (
        "pours",
        recorded_handler(
            "pours",
            "pour",
            (
                CODE_FIELD,
                HEAT_FIELD,
                ("ladle_id", "ref", "ladle", "ladle_code"),
                ("status", "member", specs.POUR_STATUSES, "open"),
                ("initial_temp_c", "opt_int"),
                ("leftover_g", "opt_int"),
                ("started_at", "text"),
                ("finished_at", "opt_text"),
            ),
            nested_specs=(
                (
                    "molds",
                    "pour_mold",
                    "pour_id",
                    (
                        ("mold_id", "ref", "mold", "mold_code"),
                        ("sequence", "int"),
                        ("poured_g", "int"),
                        ("temp_c", "opt_int"),
                        ("poured_at", "text"),
                    ),
                ),
                (
                    "readings",
                    "pour_reading",
                    "pour_id",
                    (
                        ("mold_id", "opt_ref", "mold", "mold_code"),
                        ("temp_c", "int"),
                        ("recorded_at", "text"),
                        ACTOR_FIELD,
                    ),
                ),
                (
                    "return_consumptions",
                    "return_consumption",
                    "pour_id",
                    (
                        HEAT_FIELD,
                        ("mass_g", "int"),
                    ),
                ),
            ),
        ),
    ),
    recorded_section(
        "lots",
        "lot",
        (
            CODE_FIELD,
            ("mold_id", "ref", "mold", "mold_code"),
            ("order_id", "ref", "order", "order_code"),
            OPT_HEAT_FIELD,
            ("quantity_good", "int"),
            ("quantity_scrap", "int0"),
            ("scrap_reason", "opt_member", specs.REASON_CODES),
            ("status", "member", specs.LOT_STATUSES, "in_route"),
        ),
        nested_specs=(
            (
                "route_steps",
                "route_step",
                "lot_id",
                (
                    ("step", "member", specs.ROUTE_STEPS, None),
                    ("sequence", "int"),
                    ("attempt", "int"),
                    ("status", "member", specs.STEP_STATUSES, "pending"),
                    ("operator", "opt_text"),
                    ("started_at", "opt_text"),
                    ("completed_at", "opt_text"),
                    ("duration_minutes", "opt_int"),
                    ("reason_code", "opt_member", specs.REASON_CODES),
                ),
            ),
        ),
    ),
    recorded_section(
        "treatment_units",
        "treatment_unit",
        (
            CODE_FIELD,
            ("name", "text"),
            ("kind", "member", specs.TREATMENT_UNIT_KINDS, None),
            ("max_load_g", "int"),
            ("status", "member", specs.TREATMENT_UNIT_STATUSES, "available"),
        ),
    ),
    (
        "treatment_cycles",
        recorded_handler(
            "treatment_cycles",
            "treatment_cycle",
            (
                CODE_FIELD,
                ("unit_id", "ref", "treatment_unit", "unit_code"),
                ("lot_id", "ref", "lot", "lot_code"),
                ("kind", "member", specs.TREATMENT_KINDS, None),
                ("status", "member", specs.CYCLE_STATUSES, "planned"),
                ("planned_start", "text"),
                ("planned_end", "text"),
                ("actual_start", "opt_text"),
                ("actual_end", "opt_text"),
                ("peak_temp_c", "int"),
                ("soak_minutes", "int"),
                ("load_g", "int"),
                ("hardness_hb", "opt_int"),
            ),
        ),
    ),
    (
        "inspection_plans",
        recorded_handler(
            "inspection_plans",
            "inspection_plan",
            (
                CODE_FIELD,
                PART_FIELD,
                ("alloy_id", "ref", "alloy", "alloy_code"),
                ("revision", "int"),
                ("sample_size", "int"),
                ("status", "member", specs.PLAN_STATUSES, "active"),
            ),
            nested_specs=(
                (
                    "checks",
                    "plan_check",
                    "plan_id",
                    (
                        ("name", "text"),
                        ("kind", "member", specs.CHECK_KINDS, None),
                        ("min_value", "opt_int"),
                        ("max_value", "opt_int"),
                        ("nominal_value", "opt_int"),
                    ),
                ),
            ),
        ),
    ),
    ("inspections", _inspection),
    (
        "nonconformances",
        recorded_handler(
            "nonconformances",
            "nonconformance",
            (
                CODE_FIELD,
                ("inspection_id", "opt_ref", "inspection", "inspection_code"),
                ("lot_id", "ref", "lot", "lot_code"),
                ("reason_code", "member", specs.REASON_CODES, None),
                ("severity", "member", specs.NCR_SEVERITIES, None),
                ("status", "member", specs.NCR_STATUSES, "open"),
                ("disposition", "opt_member", specs.NCR_DISPOSITIONS),
                ("description", "text"),
                ("closed_at", "opt_text"),
                ("closed_by", "opt_text"),
                ("closure_note", "opt_text"),
            ),
        ),
    ),
)

# Heat sequence plans and charge optimisation plans.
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

"""Bundle import for production entities.

Recorded state is restored as recorded (status, timestamps, lining wear),
with vocabulary and references validated loudly per row. Re-running domain
transitions would reject valid history — a poured mold's order may since
have completed — so restoration inserts the row and audits the import."""

from collections.abc import Callable
from typing import Any

from meltmark import specs
from meltmark.bundle_rows import (
    insert_recorded,
    integer,
    nested,
    opt_int,
    opt_text,
    resolve,
    row,
    text,
)
from meltmark.errors import NotFoundError
from meltmark.store import Store, utc_now

Handler = Callable[[Store, str, Any, int], None]


def _ladle(store: Store, actor: str, raw: Any, index: int) -> None:
    data = row(
        raw,
        "ladles",
        index,
        {
            "code",
            "name",
            "capacity_g",
            "status",
            "lining_heats",
            "lining_limit",
            "preheat_temp_c",
            "last_preheat_at",
            "created_at",
        },
    )
    code = text(data, "code")
    insert_recorded(
        store,
        "ladle",
        {
            "code": code,
            "name": text(data, "name"),
            "capacity_g": integer(data, "capacity_g"),
            "status": specs.check_member(
                opt_text(data, "status") or "available", specs.LADLE_STATUSES, "status"
            ),
            "lining_heats": integer(data, "lining_heats") if "lining_heats" in data else 0,
            "lining_limit": opt_int(data, "lining_limit"),
            "preheat_temp_c": opt_int(data, "preheat_temp_c"),
            "last_preheat_at": opt_text(data, "last_preheat_at"),
            "created_at": opt_text(data, "created_at") or utc_now(),
        },
        code,
    )
    store.audit(actor, "import", "ladle", code)


def _mold(store: Store, actor: str, raw: Any, index: int) -> None:
    data = row(
        raw,
        "molds",
        index,
        {
            "code",
            "order_code",
            "pattern_code",
            "alloy_code",
            "cavities",
            "casting_g",
            "gating_g",
            "riser_g",
            "status",
            "heat_code",
            "poured_g",
            "created_at",
            "poured_at",
            "shakeout_at",
        },
    )
    code = text(data, "code")
    insert_recorded(
        store,
        "mold",
        {
            "code": code,
            "order_id": resolve(store, "order", text(data, "order_code")),
            "pattern_id": resolve(store, "tooling", opt_text(data, "pattern_code")),
            "alloy_id": resolve(store, "alloy", text(data, "alloy_code")),
            "cavities": integer(data, "cavities"),
            "casting_g": integer(data, "casting_g"),
            "gating_g": integer(data, "gating_g") if "gating_g" in data else 0,
            "riser_g": integer(data, "riser_g") if "riser_g" in data else 0,
            "status": specs.check_member(
                opt_text(data, "status") or "prepared", specs.MOLD_STATUSES, "status"
            ),
            "heat_id": resolve(store, "heat", opt_text(data, "heat_code")),
            "poured_g": opt_int(data, "poured_g"),
            "created_at": opt_text(data, "created_at") or utc_now(),
            "poured_at": opt_text(data, "poured_at"),
            "shakeout_at": opt_text(data, "shakeout_at"),
        },
        code,
    )
    store.audit(actor, "import", "mold", code)


def _core(store: Store, actor: str, raw: Any, index: int) -> None:
    data = row(
        raw,
        "cores",
        index,
        {
            "code",
            "mold_code",
            "core_box_code",
            "quantity",
            "sand_g",
            "binder_g",
            "binder_kind",
            "status",
            "created_at",
        },
    )
    code = text(data, "code")
    insert_recorded(
        store,
        "core",
        {
            "code": code,
            "mold_id": resolve(store, "mold", text(data, "mold_code")),
            "core_box_id": resolve(store, "tooling", opt_text(data, "core_box_code")),
            "quantity": integer(data, "quantity"),
            "sand_g": integer(data, "sand_g"),
            "binder_g": integer(data, "binder_g"),
            "binder_kind": specs.check_member(
                text(data, "binder_kind"), specs.BINDER_KINDS, "binder kind"
            ),
            "status": specs.check_member(
                opt_text(data, "status") or "made", specs.CORE_STATUSES, "status"
            ),
            "created_at": opt_text(data, "created_at") or utc_now(),
        },
        code,
    )
    store.audit(actor, "import", "core", code)


def _pour(store: Store, actor: str, raw: Any, index: int) -> None:
    data = row(
        raw,
        "pours",
        index,
        {
            "code",
            "heat_code",
            "ladle_code",
            "status",
            "initial_temp_c",
            "leftover_g",
            "started_at",
            "finished_at",
            "created_at",
            "molds",
            "readings",
            "return_consumptions",
        },
    )
    code = text(data, "code")
    pour_id = insert_recorded(
        store,
        "pour",
        {
            "code": code,
            "heat_id": resolve(store, "heat", text(data, "heat_code")),
            "ladle_id": resolve(store, "ladle", text(data, "ladle_code")),
            "status": specs.check_member(
                opt_text(data, "status") or "open", specs.POUR_STATUSES, "status"
            ),
            "initial_temp_c": opt_int(data, "initial_temp_c"),
            "leftover_g": opt_int(data, "leftover_g"),
            "started_at": text(data, "started_at"),
            "finished_at": opt_text(data, "finished_at"),
            "created_at": opt_text(data, "created_at") or utc_now(),
        },
        code,
    )
    for j, item in enumerate(nested(data, "molds", "pours", index)):
        entry = row(
            item,
            f"pours[{index}].molds",
            j,
            {"mold_code", "sequence", "poured_g", "temp_c", "poured_at"},
        )
        insert_recorded(
            store,
            "pour_mold",
            {
                "pour_id": pour_id,
                "mold_id": resolve(store, "mold", text(entry, "mold_code")),
                "sequence": integer(entry, "sequence"),
                "poured_g": integer(entry, "poured_g"),
                "temp_c": opt_int(entry, "temp_c"),
                "poured_at": text(entry, "poured_at"),
            },
        )
    for j, item in enumerate(nested(data, "readings", "pours", index)):
        entry = row(
            item, f"pours[{index}].readings", j, {"mold_code", "temp_c", "recorded_at", "actor"}
        )
        insert_recorded(
            store,
            "pour_reading",
            {
                "pour_id": pour_id,
                "mold_id": resolve(store, "mold", opt_text(entry, "mold_code")),
                "temp_c": integer(entry, "temp_c"),
                "recorded_at": text(entry, "recorded_at"),
                "actor": text(entry, "actor"),
            },
        )
    for j, item in enumerate(nested(data, "return_consumptions", "pours", index)):
        entry = row(
            item, f"pours[{index}].return_consumptions", j, {"heat_code", "mass_g", "created_at"}
        )
        insert_recorded(
            store,
            "return_consumption",
            {
                "pour_id": pour_id,
                "heat_id": resolve(store, "heat", text(entry, "heat_code")),
                "mass_g": integer(entry, "mass_g"),
                "created_at": opt_text(entry, "created_at") or utc_now(),
            },
        )
    store.audit(actor, "import", "pour", code)


def _lot(store: Store, actor: str, raw: Any, index: int) -> None:
    data = row(
        raw,
        "lots",
        index,
        {
            "code",
            "mold_code",
            "order_code",
            "heat_code",
            "quantity_good",
            "quantity_scrap",
            "scrap_reason",
            "status",
            "created_at",
            "route_steps",
        },
    )
    code = text(data, "code")
    reason = opt_text(data, "scrap_reason")
    lot_id = insert_recorded(
        store,
        "lot",
        {
            "code": code,
            "mold_id": resolve(store, "mold", text(data, "mold_code")),
            "order_id": resolve(store, "order", text(data, "order_code")),
            "heat_id": resolve(store, "heat", opt_text(data, "heat_code")),
            "quantity_good": integer(data, "quantity_good"),
            "quantity_scrap": integer(data, "quantity_scrap") if "quantity_scrap" in data else 0,
            "scrap_reason": (
                specs.check_member(reason, specs.REASON_CODES, "scrap reason") if reason else None
            ),
            "status": specs.check_member(
                opt_text(data, "status") or "in_route", specs.LOT_STATUSES, "status"
            ),
            "created_at": opt_text(data, "created_at") or utc_now(),
        },
        code,
    )
    for j, item in enumerate(nested(data, "route_steps", "lots", index)):
        entry = row(
            item,
            f"lots[{index}].route_steps",
            j,
            {
                "step",
                "sequence",
                "attempt",
                "status",
                "operator",
                "started_at",
                "completed_at",
                "duration_minutes",
                "reason_code",
            },
        )
        step_reason = opt_text(entry, "reason_code")
        insert_recorded(
            store,
            "route_step",
            {
                "lot_id": lot_id,
                "step": specs.check_member(text(entry, "step"), specs.ROUTE_STEPS, "route step"),
                "sequence": integer(entry, "sequence"),
                "attempt": integer(entry, "attempt") if "attempt" in entry else 1,
                "status": specs.check_member(
                    opt_text(entry, "status") or "pending", specs.STEP_STATUSES, "status"
                ),
                "operator": opt_text(entry, "operator"),
                "started_at": opt_text(entry, "started_at"),
                "completed_at": opt_text(entry, "completed_at"),
                "duration_minutes": opt_int(entry, "duration_minutes"),
                "reason_code": (
                    specs.check_member(step_reason, specs.REASON_CODES, "reason")
                    if step_reason
                    else None
                ),
            },
        )
    store.audit(actor, "import", "lot", code)


def _unit(store: Store, actor: str, raw: Any, index: int) -> None:
    data = row(
        raw,
        "treatment_units",
        index,
        {"code", "name", "kind", "max_load_g", "status", "created_at"},
    )
    code = text(data, "code")
    insert_recorded(
        store,
        "treatment_unit",
        {
            "code": code,
            "name": text(data, "name"),
            "kind": specs.check_member(text(data, "kind"), specs.TREATMENT_UNIT_KINDS, "unit kind"),
            "max_load_g": integer(data, "max_load_g"),
            "status": specs.check_member(
                opt_text(data, "status") or "available",
                specs.TREATMENT_UNIT_STATUSES,
                "status",
            ),
            "created_at": opt_text(data, "created_at") or utc_now(),
        },
        code,
    )
    store.audit(actor, "import", "treatment_unit", code)


def _cycle(store: Store, actor: str, raw: Any, index: int) -> None:
    data = row(
        raw,
        "treatment_cycles",
        index,
        {
            "code",
            "unit_code",
            "lot_code",
            "kind",
            "status",
            "planned_start",
            "planned_end",
            "actual_start",
            "actual_end",
            "peak_temp_c",
            "soak_minutes",
            "load_g",
            "hardness_hb",
            "created_at",
        },
    )
    code = text(data, "code")
    insert_recorded(
        store,
        "treatment_cycle",
        {
            "code": code,
            "unit_id": resolve(store, "treatment_unit", text(data, "unit_code")),
            "lot_id": resolve(store, "lot", text(data, "lot_code")),
            "kind": specs.check_member(text(data, "kind"), specs.TREATMENT_KINDS, "kind"),
            "status": specs.check_member(
                opt_text(data, "status") or "planned", specs.CYCLE_STATUSES, "status"
            ),
            "planned_start": text(data, "planned_start"),
            "planned_end": text(data, "planned_end"),
            "actual_start": opt_text(data, "actual_start"),
            "actual_end": opt_text(data, "actual_end"),
            "peak_temp_c": integer(data, "peak_temp_c"),
            "soak_minutes": integer(data, "soak_minutes"),
            "load_g": integer(data, "load_g"),
            "hardness_hb": opt_int(data, "hardness_hb"),
            "created_at": opt_text(data, "created_at") or utc_now(),
        },
        code,
    )
    store.audit(actor, "import", "treatment_cycle", code)


def _plan(store: Store, actor: str, raw: Any, index: int) -> None:
    data = row(
        raw,
        "inspection_plans",
        index,
        {
            "code",
            "part_number",
            "alloy_code",
            "revision",
            "sample_size",
            "status",
            "created_at",
            "checks",
        },
    )
    code = text(data, "code")
    plan_id = insert_recorded(
        store,
        "inspection_plan",
        {
            "code": code,
            "part_number": text(data, "part_number"),
            "alloy_id": resolve(store, "alloy", text(data, "alloy_code")),
            "revision": integer(data, "revision") if "revision" in data else 1,
            "sample_size": integer(data, "sample_size") if "sample_size" in data else 1,
            "status": specs.check_member(
                opt_text(data, "status") or "active", specs.PLAN_STATUSES, "status"
            ),
            "created_at": opt_text(data, "created_at") or utc_now(),
        },
        code,
    )
    for j, item in enumerate(nested(data, "checks", "inspection_plans", index)):
        entry = row(
            item,
            f"inspection_plans[{index}].checks",
            j,
            {"name", "kind", "min_value", "max_value", "nominal_value"},
        )
        insert_recorded(
            store,
            "plan_check",
            {
                "plan_id": plan_id,
                "name": text(entry, "name"),
                "kind": specs.check_member(text(entry, "kind"), specs.CHECK_KINDS, "check kind"),
                "min_value": opt_int(entry, "min_value"),
                "max_value": opt_int(entry, "max_value"),
                "nominal_value": opt_int(entry, "nominal_value"),
            },
        )
    store.audit(actor, "import", "inspection_plan", code)


def _inspection(store: Store, actor: str, raw: Any, index: int) -> None:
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
            "status": specs.check_member(
                opt_text(data, "status") or "open", specs.INSPECTION_STATUSES, "status"
            ),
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


def _ncr(store: Store, actor: str, raw: Any, index: int) -> None:
    data = row(
        raw,
        "nonconformances",
        index,
        {
            "code",
            "inspection_code",
            "lot_code",
            "reason_code",
            "severity",
            "status",
            "disposition",
            "description",
            "created_at",
            "closed_at",
            "closed_by",
            "closure_note",
        },
    )
    code = text(data, "code")
    disposition = opt_text(data, "disposition")
    insert_recorded(
        store,
        "nonconformance",
        {
            "code": code,
            "inspection_id": resolve(store, "inspection", opt_text(data, "inspection_code")),
            "lot_id": resolve(store, "lot", text(data, "lot_code")),
            "reason_code": specs.check_member(
                text(data, "reason_code"), specs.REASON_CODES, "reason"
            ),
            "severity": specs.check_member(
                text(data, "severity"), specs.NCR_SEVERITIES, "severity"
            ),
            "status": specs.check_member(
                opt_text(data, "status") or "open", specs.NCR_STATUSES, "status"
            ),
            "disposition": (
                specs.check_member(disposition, specs.NCR_DISPOSITIONS, "disposition")
                if disposition
                else None
            ),
            "description": text(data, "description"),
            "created_at": opt_text(data, "created_at") or utc_now(),
            "closed_at": opt_text(data, "closed_at"),
            "closed_by": opt_text(data, "closed_by"),
            "closure_note": opt_text(data, "closure_note"),
        },
        code,
    )
    store.audit(actor, "import", "nonconformance", code)


PRODUCTION_SECTIONS: tuple[tuple[str, Handler], ...] = (
    ("ladles", _ladle),
    ("molds", _mold),
    ("cores", _core),
    ("pours", _pour),
    ("lots", _lot),
    ("treatment_units", _unit),
    ("treatment_cycles", _cycle),
    ("inspection_plans", _plan),
    ("inspections", _inspection),
    ("nonconformances", _ncr),
)

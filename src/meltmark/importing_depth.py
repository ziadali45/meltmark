"""Bundle import for sand, lab, crew, safety and returns sections.

Recorded state is restored by business code without re-applying effects:
sand stock already reflects its events and consumption, labour cost
already reflects overtime, and a return's credit note is restored as the
credit_notes section recorded it, then linked here."""

from typing import Any

from meltmark import specs
from meltmark.bundle_rows import ACTOR_FIELD as _ACTOR
from meltmark.bundle_rows import ASSET_CODE0_FIELD as _ASSET_CODE0
from meltmark.bundle_rows import CLOSED_AT_FIELD as _CLOSED_AT
from meltmark.bundle_rows import CODE_FIELD as _CODE
from meltmark.bundle_rows import COST_PER_KG_FIELD as _COST_PER_KG
from meltmark.bundle_rows import CUSTOMER_FIELD as _CUSTOMER
from meltmark.bundle_rows import DECIDED_FIELD as _DECIDED
from meltmark.bundle_rows import DESCRIPTION_FIELD as _DESCRIPTION
from meltmark.bundle_rows import EMPLOYEE_FIELD as _EMPLOYEE
from meltmark.bundle_rows import HEAT_FIELD as _HEAT
from meltmark.bundle_rows import LOT_FIELD as _LOT
from meltmark.bundle_rows import MOLD_FIELD as _MOLD
from meltmark.bundle_rows import NOTES_FIELD as _NOTES
from meltmark.bundle_rows import OPT_ALLOY_FIELD as _OPT_ALLOY
from meltmark.bundle_rows import OPT_HEAT_FIELD as _OPT_HEAT
from meltmark.bundle_rows import OPT_LOT_FIELD as _OPT_LOT
from meltmark.bundle_rows import OPT_MOLD_FIELD as _OPT_MOLD
from meltmark.bundle_rows import PART_FIELD as _PART
from meltmark.bundle_rows import QUANTITY_GOOD_FIELD as _QUANTITY_GOOD
from meltmark.bundle_rows import SHIFT_MINUTES_FIELD as _SHIFT_MINUTES
from meltmark.bundle_rows import SUBMITTED_FIELD as _SUBMITTED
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
            _COST_PER_KG,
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
            _OPT_MOLD,
            _ACTOR,
        ),
    ),
    recorded_section(
        "mold_sand_consumption",
        "mold_sand_consumption",
        (
            _MOLD,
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
            _EMPLOYEE,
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
            _EMPLOYEE,
            ("target_kind", "member", specs.LABOUR_TARGETS, None),
            _OPT_HEAT,
            ("order_id", "opt_ref", "order", "order_code"),
            ("work_order_id", "opt_ref", "work_order", "work_order_code"),
            _OPT_LOT,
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
            _DESCRIPTION,
            ("employee_code", "text0"),
            ("status", "member", specs.INCIDENT_STATUSES, "open"),
            ("corrective_action", "text0"),
            _ACTOR,
            _CLOSED_AT,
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
            _ASSET_CODE0,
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


LINE_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "moulding_lines",
        "moulding_line",
        (
            _CODE,
            ("name", "text"),
            ("status", "member", specs.LINE_STATUSES, "active"),
            _SHIFT_MINUTES,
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
            _LOT,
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
            _HEAT,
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
            _CUSTOMER,
            _PART,
            _OPT_ALLOY,
            ("quantity_planned", "int"),
            ("quantity_poured", "int"),
            _QUANTITY_GOOD,
            ("status", "member", specs.TRIAL_STATUSES, "planned"),
            ("planned_on", "text"),
            ("poured_on", "opt_text"),
            _SUBMITTED,
            _DECIDED,
            ("findings", "text0"),
            _ACTOR,
        ),
    ),
)

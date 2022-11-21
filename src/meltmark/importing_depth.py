"""Bundle import for sand, lab, crew, safety and returns sections.

Recorded state is restored by business code without re-applying effects:
sand stock already reflects its events and consumption, labour cost
already reflects overtime, and a return's credit note is restored as the
credit_notes section recorded it, then linked here."""

from typing import Any

from meltmark import specs
from meltmark.bundle_rows import Handler, insert_recorded, nested, recorded_handler, resolve, row
from meltmark.bundle_rows import integer as _int
from meltmark.bundle_rows import member as _member
from meltmark.bundle_rows import opt_int as _opt_int
from meltmark.bundle_rows import opt_text as _opt_text
from meltmark.bundle_rows import text as _text
from meltmark.errors import NotFoundError
from meltmark.store import Store, utc_now

DEPTH_SECTIONS: tuple[tuple[str, Handler], ...] = (
    (
        "sand_batches",
        recorded_handler(
            "sand_batches",
            "sand_batch",
            (
                ("code", "text"),
                ("name", "text"),
                ("kind", "member", specs.SAND_KINDS, None),
                ("status", "member", specs.SAND_BATCH_STATUSES, "active"),
                ("stock_g", "int0"),
                ("cost_cents_per_kg", "int0"),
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
    ),
    (
        "sand_tests",
        recorded_handler(
            "sand_tests",
            "sand_test",
            (
                ("code", "text"),
                ("batch_id", "ref", "sand_batch", "batch_code"),
                ("moisture_bp", "int"),
                ("permeability", "int"),
                ("green_strength_dkpa", "int"),
                ("clay_bp", "int"),
                ("verdict", "member", specs.SAND_VERDICTS, None),
                ("tested_at", "text"),
                ("actor", "text"),
                ("notes", "text0"),
            ),
        ),
    ),
    (
        "sand_events",
        recorded_handler(
            "sand_events",
            "sand_event",
            (
                ("code", "text"),
                ("batch_id", "ref", "sand_batch", "batch_code"),
                ("kind", "member", specs.SAND_EVENT_KINDS, None),
                ("mass_g", "int"),
                ("notes", "text0"),
                ("mold_id", "opt_ref", "mold", "mold_code"),
                ("actor", "text"),
            ),
        ),
    ),
    (
        "mold_sand_consumption",
        recorded_handler(
            "mold_sand_consumption",
            "mold_sand_consumption",
            (
                ("mold_id", "ref", "mold", "mold_code"),
                ("batch_id", "ref", "sand_batch", "batch_code"),
                ("mass_g", "int"),
                ("cost_milli_cents", "int0"),
                ("test_code", "text0"),
                ("actor", "text"),
            ),
            audit_field="mold_code",
        ),
    ),
    (
        "spectrometer_readings",
        recorded_handler(
            "spectrometer_readings",
            "spectrometer_reading",
            (
                ("code", "text"),
                ("heat_id", "ref", "heat", "heat_code"),
                ("sample_kind", "member", specs.SAMPLE_KINDS, None),
                ("taken_at", "text"),
                ("actor", "text"),
                ("notes", "text0"),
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
    ),
    (
        "heat_decisions",
        recorded_handler(
            "heat_decisions",
            "heat_decision",
            (
                ("code", "text"),
                ("heat_id", "ref", "heat", "heat_code"),
                ("reading_id", "opt_ref", "spectrometer_reading", "reading_code"),
                ("decision", "member", specs.HEAT_DECISIONS, None),
                ("reason", "text0"),
                ("actor", "text"),
            ),
        ),
    ),
    (
        "correction_additions",
        recorded_handler(
            "correction_additions",
            "correction_addition",
            (
                ("code", "text"),
                ("heat_id", "ref", "heat", "heat_code"),
                ("element", "element"),
                ("grams", "int"),
                ("grade_bp", "int"),
                ("recovery_bp", "int"),
                ("predicted_ppm", "int"),
                ("actor", "text"),
            ),
        ),
    ),
)


CREW_SECTIONS: tuple[tuple[str, Handler], ...] = (
    (
        "employees",
        recorded_handler(
            "employees",
            "employee",
            (
                ("code", "text"),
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
    ),
    (
        "shifts",
        recorded_handler(
            "shifts",
            "shift",
            (
                ("code", "text"),
                ("name", "text"),
                ("start_minute", "int"),
                ("end_minute", "int"),
            ),
        ),
    ),
    (
        "shift_rosters",
        recorded_handler(
            "shift_rosters",
            "shift_roster",
            (
                ("code", "text"),
                ("employee_id", "ref", "employee", "employee_code"),
                ("shift_id", "ref", "shift", "shift_code"),
                ("work_date", "text"),
            ),
            created=False,
        ),
    ),
    (
        "labour_bookings",
        recorded_handler(
            "labour_bookings",
            "labour_booking",
            (
                ("code", "text"),
                ("employee_id", "ref", "employee", "employee_code"),
                ("target_kind", "member", specs.LABOUR_TARGETS, None),
                ("heat_id", "opt_ref", "heat", "heat_code"),
                ("order_id", "opt_ref", "order", "order_code"),
                ("work_order_id", "opt_ref", "work_order", "work_order_code"),
                ("lot_id", "opt_ref", "lot", "lot_code"),
                ("step", "text0"),
                ("work_date", "text"),
                ("minutes", "int"),
                ("regular_minutes", "int"),
                ("overtime_minutes", "int0"),
                ("rate_cents_per_minute", "int0"),
                ("cost_milli_cents", "int0"),
                ("actor", "text"),
            ),
        ),
    ),
)


SAFETY_RMA_SECTIONS: tuple[tuple[str, Handler], ...] = (
    (
        "incidents",
        recorded_handler(
            "incidents",
            "incident",
            (
                ("code", "text"),
                ("kind", "member", specs.INCIDENT_KINDS, None),
                ("severity", "member", specs.INCIDENT_SEVERITIES, None),
                ("occurred_at", "text"),
                ("location", "text0"),
                ("description", "text"),
                ("employee_code", "text0"),
                ("status", "member", specs.INCIDENT_STATUSES, "open"),
                ("corrective_action", "text0"),
                ("actor", "text"),
                ("closed_at", "opt_text"),
            ),
        ),
    ),
    (
        "permits",
        recorded_handler(
            "permits",
            "permit",
            (
                ("code", "text"),
                ("name", "text"),
                ("kind", "member", specs.PERMIT_KINDS, None),
                ("issuer", "text0"),
                ("valid_from", "text"),
                ("expires_on", "text"),
                ("asset_kind", "text0"),
                ("asset_code", "text0"),
                ("status", "member", specs.PERMIT_STATUSES, "active"),
            ),
        ),
    ),
    (
        "emissions_readings",
        recorded_handler(
            "emissions_readings",
            "emissions_reading",
            (
                ("code", "text"),
                ("permit_id", "opt_ref", "permit", "permit_code"),
                ("pollutant", "text"),
                ("measured_milli", "int"),
                ("limit_milli", "int"),
                ("unit", "text0"),
                ("verdict", "text"),
                ("taken_at", "text"),
                ("actor", "text"),
            ),
        ),
    ),
    (
        "equipment_inspections",
        recorded_handler(
            "equipment_inspections",
            "equipment_inspection",
            (
                ("code", "text"),
                ("equipment_kind", "member", specs.EQUIPMENT_KINDS, None),
                ("equipment_code", "text"),
                ("due_on", "text"),
                ("inspected_on", "opt_text"),
                ("result", "opt_member", specs.INSPECTION_RESULTS),
                ("inspector", "text0"),
                ("notes", "text0"),
            ),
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

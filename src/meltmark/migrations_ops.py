"""Operations schema migrations (11 onwards): purchasing,
shipments and billing. Append-only; SQL text is byte-identical to
the shipped migrations it was split from."""

from meltmark import migrations_columns as columns
from meltmark.migrations_columns import EMPLOYEE_ID_NN as _EMPLOYEE_ID_NN
from meltmark.migrations_columns import REFERENCE_DEFAULT as _REFERENCE_DEFAULT
from meltmark.migrations_columns import SHIPMENT_ID_NN as _SHIPMENT_ID_NN
from meltmark.migrations_columns import STATUS_ACTIVE as _STATUS_ACTIVE
from meltmark.migrations_columns import STATUS_OPEN_COL as _STATUS_OPEN_COL
from meltmark.migrations_columns import STATUS_PLANNED as _STATUS_PLANNED
from meltmark.migrations_core import ACTOR_CREATED, CODE, CREATED, ID_CODE

OPS_MIGRATIONS: tuple[tuple[int, str], ...] = (
    (
        11,
        f"""
        CREATE TABLE suppliers (
            id INTEGER PRIMARY KEY,
            {CODE}
            name TEXT NOT NULL,
            contact TEXT NOT NULL DEFAULT '',
            lead_time_days INTEGER NOT NULL DEFAULT 0,
            payment_terms_days INTEGER NOT NULL DEFAULT 0,
            {_STATUS_ACTIVE}
            {CREATED}
        );
        CREATE TABLE purchase_orders (
            id INTEGER PRIMARY KEY,
            {CODE}
            {columns.SUPPLIER_ID}
            {columns.STATUS_DRAFT}
            ordered_at TEXT,
            expected_at TEXT,
            {columns.NOTES_COL}
            {CREATED}
        );
        CREATE TABLE po_lines (
            id INTEGER PRIMARY KEY,
            po_id INTEGER NOT NULL REFERENCES purchase_orders(id),
            line_no INTEGER NOT NULL,
            kind TEXT NOT NULL,
            grade TEXT NOT NULL DEFAULT '',
            {columns.ALLOY_ID}
            quantity_g INTEGER NOT NULL,
            received_g INTEGER NOT NULL DEFAULT 0,
            unit_cost_cents_per_kg INTEGER NOT NULL DEFAULT 0,
            delivery_date TEXT,
            UNIQUE (po_id, line_no)
        );
        CREATE TABLE goods_receipts (
            id INTEGER PRIMARY KEY,
            {CODE}
            po_line_id INTEGER NOT NULL REFERENCES po_lines(id),
            material_lot_id INTEGER NOT NULL REFERENCES material_lots(id),
            {columns.MASS_G}
            cert_ref TEXT NOT NULL DEFAULT '',
            received_at TEXT NOT NULL,
            actor TEXT NOT NULL,
            {CREATED}
        );
        ALTER TABLE material_lots ADD COLUMN supplier_id INTEGER REFERENCES suppliers(id);
        ALTER TABLE material_lots ADD COLUMN cert_ref TEXT NOT NULL DEFAULT '';
        """,
    ),
    (
        12,
        f"""
        CREATE TABLE shipments (
            id INTEGER PRIMARY KEY,
            {CODE}
            {columns.CUSTOMER_ID}
            {columns.STATUS_DRAFT}
            carrier TEXT NOT NULL DEFAULT '',
            {_REFERENCE_DEFAULT}
            dispatched_at TEXT,
            delivered_at TEXT,
            {CREATED}
        );
        CREATE TABLE shipment_lines (
            id INTEGER PRIMARY KEY,
            {_SHIPMENT_ID_NN}
            {columns.LOT_ID_NN}
            order_id INTEGER NOT NULL REFERENCES orders(id),
            {columns.QUANTITY}
            unit_weight_g INTEGER NOT NULL,
            packing_g INTEGER NOT NULL DEFAULT 0,
            UNIQUE (shipment_id, lot_id)
        );
        """,
    ),
    (
        13,
        f"""
        CREATE TABLE invoices (
            id INTEGER PRIMARY KEY,
            {CODE}
            {columns.CUSTOMER_ID}
            {_SHIPMENT_ID_NN}
            {columns.STATUS_DRAFT}
            tax_bp INTEGER NOT NULL DEFAULT 0,
            subtotal_cents INTEGER NOT NULL,
            tax_cents INTEGER NOT NULL,
            total_cents INTEGER NOT NULL,
            issued_at TEXT,
            due_date TEXT,
            {CREATED}
        );
        CREATE TABLE invoice_lines (
            id INTEGER PRIMARY KEY,
            invoice_id INTEGER NOT NULL REFERENCES invoices(id),
            shipment_line_id INTEGER NOT NULL REFERENCES shipment_lines(id),
            {columns.QUANTITY}
            unit_price_cents INTEGER NOT NULL,
            amount_cents INTEGER NOT NULL,
            tax_cents INTEGER NOT NULL DEFAULT 0
        );
        CREATE TABLE credit_notes (
            id INTEGER PRIMARY KEY,
            {CODE}
            {columns.CUSTOMER_ID}
            invoice_id INTEGER REFERENCES invoices(id),
            ncr_id INTEGER REFERENCES nonconformances(id),
            return_ref TEXT NOT NULL DEFAULT '',
            amount_cents INTEGER NOT NULL,
            reason TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'issued',
            {CREATED}
        );
        CREATE TABLE payments (
            id INTEGER PRIMARY KEY,
            {CODE}
            {columns.CUSTOMER_ID}
            amount_cents INTEGER NOT NULL,
            method TEXT NOT NULL DEFAULT 'bank_transfer',
            {_REFERENCE_DEFAULT}
            received_at TEXT NOT NULL,
            {CREATED}
        );
        CREATE TABLE payment_allocations (
            id INTEGER PRIMARY KEY,
            payment_id INTEGER NOT NULL REFERENCES payments(id),
            invoice_id INTEGER NOT NULL REFERENCES invoices(id),
            amount_cents INTEGER NOT NULL,
            UNIQUE (payment_id, invoice_id)
        );
        """,
    ),
    (
        14,
        f"""
        CREATE TABLE schedule_entries (
            id INTEGER PRIMARY KEY,
            {CODE}
            kind TEXT NOT NULL,
            {columns.ASSET_KIND}
            {columns.ASSET_CODE}
            {columns.HEAT_ID}
            cycle_id INTEGER REFERENCES treatment_cycles(id),
            work_order_id INTEGER REFERENCES work_orders(id),
            title TEXT NOT NULL DEFAULT '',
            starts_at TEXT NOT NULL,
            ends_at TEXT NOT NULL,
            {_STATUS_PLANNED}
            {CREATED}
        );
        CREATE TABLE schedule_changes (
            id INTEGER PRIMARY KEY,
            entry_id INTEGER NOT NULL REFERENCES schedule_entries(id),
            old_starts_at TEXT NOT NULL,
            old_ends_at TEXT NOT NULL,
            new_starts_at TEXT NOT NULL,
            new_ends_at TEXT NOT NULL,
            reason TEXT NOT NULL,
            actor TEXT NOT NULL,
            {CREATED}
        );
        """,
    ),
    (
        15,
        f"""
        CREATE TABLE scrap_events (
            id INTEGER PRIMARY KEY,
            {columns.LOT_ID_NN}
            {columns.QUANTITY}
            reason_code TEXT NOT NULL,
            step TEXT NOT NULL DEFAULT '',
            actor TEXT NOT NULL,
            {CREATED}
        );
        """,
    ),
    (
        16,
        f"""
        CREATE TABLE sand_batches (
            {ID_CODE}
            name TEXT NOT NULL, kind TEXT NOT NULL,
            {_STATUS_ACTIVE}
            stock_g INTEGER NOT NULL DEFAULT 0,
            cost_cents_per_kg INTEGER NOT NULL DEFAULT 0,
            moisture_min_bp INTEGER NOT NULL, moisture_max_bp INTEGER NOT NULL,
            permeability_min INTEGER NOT NULL, permeability_max INTEGER NOT NULL,
            green_strength_min_dkpa INTEGER NOT NULL,
            green_strength_max_dkpa INTEGER NOT NULL,
            clay_min_bp INTEGER NOT NULL, clay_max_bp INTEGER NOT NULL,
            {CREATED}
        );
        CREATE TABLE sand_tests (
            {ID_CODE}
            batch_id INTEGER NOT NULL REFERENCES sand_batches(id),
            moisture_bp INTEGER NOT NULL, permeability INTEGER NOT NULL,
            green_strength_dkpa INTEGER NOT NULL, clay_bp INTEGER NOT NULL,
            verdict TEXT NOT NULL, tested_at TEXT NOT NULL,
            actor TEXT NOT NULL, notes TEXT NOT NULL DEFAULT '',
            {CREATED}
        );
        CREATE TABLE sand_events (
            {ID_CODE}
            batch_id INTEGER NOT NULL REFERENCES sand_batches(id),
            kind TEXT NOT NULL, mass_g INTEGER NOT NULL,
            mold_id INTEGER REFERENCES molds(id),
            actor TEXT NOT NULL, notes TEXT NOT NULL DEFAULT '',
            {CREATED}
        );
        CREATE TABLE mold_sand_consumption (
            id INTEGER PRIMARY KEY,
            mold_id INTEGER NOT NULL UNIQUE REFERENCES molds(id),
            batch_id INTEGER NOT NULL REFERENCES sand_batches(id),
            mass_g INTEGER NOT NULL, cost_milli_cents INTEGER NOT NULL,
            test_code TEXT NOT NULL DEFAULT '',
            {ACTOR_CREATED}
        );
        """,
    ),
    (
        17,
        f"""
        CREATE TABLE spectrometer_readings (
            {ID_CODE}
            {columns.HEAT_ID_NN}
            sample_kind TEXT NOT NULL, taken_at TEXT NOT NULL,
            actor TEXT NOT NULL, notes TEXT NOT NULL DEFAULT '',
            {CREATED}
        );
        CREATE TABLE reading_elements (
            id INTEGER PRIMARY KEY,
            reading_id INTEGER NOT NULL REFERENCES spectrometer_readings(id),
            element TEXT NOT NULL, ppm INTEGER NOT NULL,
            UNIQUE (reading_id, element)
        );
        CREATE TABLE heat_decisions (
            {ID_CODE}
            {columns.HEAT_ID_NN}
            reading_id INTEGER REFERENCES spectrometer_readings(id),
            decision TEXT NOT NULL, reason TEXT NOT NULL DEFAULT '',
            {ACTOR_CREATED}
        );
        CREATE TABLE correction_additions (
            {ID_CODE}
            {columns.HEAT_ID_NN}
            element TEXT NOT NULL, grams INTEGER NOT NULL,
            grade_bp INTEGER NOT NULL, recovery_bp INTEGER NOT NULL,
            predicted_ppm INTEGER NOT NULL,
            {ACTOR_CREATED}
        );
        """,
    ),
    (
        18,
        f"""
        CREATE TABLE employees (
            {ID_CODE}
            name TEXT NOT NULL, role TEXT NOT NULL,
            rate_cents_per_minute INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'active', hired_on TEXT,
            {CREATED}
        );
        CREATE TABLE employee_skills (
            id INTEGER PRIMARY KEY,
            {_EMPLOYEE_ID_NN}
            skill TEXT NOT NULL, level INTEGER NOT NULL DEFAULT 1,
            certified_until TEXT, UNIQUE (employee_id, skill)
        );
        CREATE TABLE shifts (
            {ID_CODE}
            name TEXT NOT NULL, start_minute INTEGER NOT NULL,
            end_minute INTEGER NOT NULL, {CREATED}
        );
        CREATE TABLE shift_rosters (
            {ID_CODE}
            {_EMPLOYEE_ID_NN}
            shift_id INTEGER NOT NULL REFERENCES shifts(id),
            work_date TEXT NOT NULL,
            UNIQUE (employee_id, shift_id, work_date)
        );
        CREATE TABLE labour_bookings (
            {ID_CODE}
            {_EMPLOYEE_ID_NN}
            target_kind TEXT NOT NULL,
            {columns.HEAT_ID}
            order_id INTEGER REFERENCES orders(id),
            work_order_id INTEGER REFERENCES work_orders(id),
            lot_id INTEGER REFERENCES lots(id), step TEXT NOT NULL DEFAULT '',
            work_date TEXT NOT NULL, minutes INTEGER NOT NULL,
            regular_minutes INTEGER NOT NULL, overtime_minutes INTEGER NOT NULL,
            rate_cents_per_minute INTEGER NOT NULL,
            cost_milli_cents INTEGER NOT NULL,
            {ACTOR_CREATED}
        );
        """,
    ),
    (
        19,
        f"""
        CREATE TABLE incidents (
            {ID_CODE}
            kind TEXT NOT NULL, severity TEXT NOT NULL,
            occurred_at TEXT NOT NULL, location TEXT NOT NULL DEFAULT '',
            description TEXT NOT NULL, employee_code TEXT NOT NULL DEFAULT '',
            {_STATUS_OPEN_COL}
            corrective_action TEXT NOT NULL DEFAULT '',
            actor TEXT NOT NULL, closed_at TEXT, {CREATED}
        );
        CREATE TABLE permits (
            {ID_CODE}
            name TEXT NOT NULL, kind TEXT NOT NULL,
            issuer TEXT NOT NULL DEFAULT '',
            valid_from TEXT NOT NULL, expires_on TEXT NOT NULL,
            asset_kind TEXT NOT NULL DEFAULT '', asset_code TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'active', {CREATED}
        );
        CREATE TABLE emissions_readings (
            {ID_CODE}
            permit_id INTEGER REFERENCES permits(id),
            pollutant TEXT NOT NULL, measured_milli INTEGER NOT NULL,
            limit_milli INTEGER NOT NULL, unit TEXT NOT NULL DEFAULT 'mg/m3',
            verdict TEXT NOT NULL, taken_at TEXT NOT NULL,
            {ACTOR_CREATED}
        );
        CREATE TABLE equipment_inspections (
            {ID_CODE}
            equipment_kind TEXT NOT NULL, equipment_code TEXT NOT NULL,
            due_on TEXT NOT NULL, inspected_on TEXT,
            result TEXT, inspector TEXT NOT NULL DEFAULT '',
            {columns.NOTES_COL} {CREATED}
        );
        """,
    ),
    (
        20,
        f"""
        CREATE TABLE customer_returns (
            {ID_CODE}
            {columns.CUSTOMER_ID}
            {_SHIPMENT_ID_NN}
            invoice_id INTEGER REFERENCES invoices(id),
            status TEXT NOT NULL DEFAULT 'authorised',
            reason_code TEXT NOT NULL, notes TEXT NOT NULL DEFAULT '',
            received_at TEXT, {ACTOR_CREATED}
        );
        CREATE TABLE return_lines (
            id INTEGER PRIMARY KEY,
            return_id INTEGER NOT NULL REFERENCES customer_returns(id),
            shipment_line_id INTEGER NOT NULL REFERENCES shipment_lines(id),
            {columns.QUANTITY} received_quantity INTEGER,
            disposition TEXT NOT NULL DEFAULT 'pending',
            credit_note_id INTEGER REFERENCES credit_notes(id),
            {columns.NOTES_COL}
            UNIQUE (return_id, shipment_line_id)
        );
        """,
    ),
    (
        21,
        """
        CREATE INDEX idx_orders_customer ON orders (customer_id, status);
        CREATE INDEX idx_heats_furnace ON heats (furnace_id, status);
        CREATE INDEX idx_heats_alloy ON heats (alloy_id);
        CREATE INDEX idx_charge_lines_heat ON charge_lines (heat_id);
        CREATE INDEX idx_charge_lines_lot ON charge_lines (material_lot_id);
        CREATE INDEX idx_audit_entity ON audit (entity, entity_code);
        CREATE INDEX idx_molds_order ON molds (order_id, status);
        CREATE INDEX idx_molds_pattern ON molds (pattern_id);
        CREATE INDEX idx_cores_mold ON cores (mold_id);
        CREATE INDEX idx_pours_heat ON pours (heat_id, status);
        CREATE INDEX idx_pour_molds_pour ON pour_molds (pour_id);
        CREATE INDEX idx_pour_molds_mold ON pour_molds (mold_id);
        CREATE INDEX idx_pour_readings_pour ON pour_readings (pour_id);
        CREATE INDEX idx_lots_mold ON lots (mold_id);
        CREATE INDEX idx_lots_order ON lots (order_id, status);
        CREATE INDEX idx_route_steps_lot ON route_steps (lot_id, status);
        CREATE INDEX idx_treatment_cycles_unit ON treatment_cycles (unit_id, status);
        CREATE INDEX idx_inspections_lot ON inspections (lot_id, status);
        CREATE INDEX idx_inspection_results_inspection
            ON inspection_results (inspection_id);
        CREATE INDEX idx_nonconformances_lot ON nonconformances (lot_id, status);
        CREATE INDEX idx_material_lots_alloy
            ON material_lots (alloy_id, kind);
        CREATE INDEX idx_material_consumptions_lot
            ON material_consumptions (lot_id);
        CREATE INDEX idx_meter_readings_asset
            ON meter_readings (asset_kind, asset_code);
        CREATE INDEX idx_energy_entries_asset
            ON energy_entries (asset_kind, asset_code);
        CREATE INDEX idx_maintenance_plans_asset
            ON maintenance_plans (asset_kind, asset_code);
        CREATE INDEX idx_work_orders_asset ON work_orders (asset_kind, asset_code);
        CREATE INDEX idx_work_orders_status ON work_orders (status, due_at);
        CREATE INDEX idx_quotations_customer ON quotations (customer_id, status);
        CREATE INDEX idx_quote_lines_quote ON quote_lines (quote_id);
        CREATE INDEX idx_purchase_orders_supplier
            ON purchase_orders (supplier_id, status);
        CREATE INDEX idx_po_lines_po ON po_lines (po_id);
        CREATE INDEX idx_goods_receipts_line ON goods_receipts (po_line_id);
        CREATE INDEX idx_shipments_customer ON shipments (customer_id, status);
        CREATE INDEX idx_shipment_lines_shipment ON shipment_lines (shipment_id);
        CREATE INDEX idx_shipment_lines_lot ON shipment_lines (lot_id);
        CREATE INDEX idx_invoices_customer ON invoices (customer_id, status);
        CREATE INDEX idx_invoice_lines_invoice ON invoice_lines (invoice_id);
        CREATE INDEX idx_credit_notes_invoice ON credit_notes (invoice_id, status);
        CREATE INDEX idx_payments_customer ON payments (customer_id);
        CREATE INDEX idx_payment_allocations_payment
            ON payment_allocations (payment_id);
        CREATE INDEX idx_payment_allocations_invoice
            ON payment_allocations (invoice_id);
        CREATE INDEX idx_schedule_entries_asset
            ON schedule_entries (asset_kind, asset_code, starts_at);
        CREATE INDEX idx_scrap_events_lot ON scrap_events (lot_id);
        CREATE INDEX idx_sand_tests_batch ON sand_tests (batch_id, created_at);
        CREATE INDEX idx_sand_events_batch ON sand_events (batch_id);
        CREATE INDEX idx_mold_sand_consumption_batch
            ON mold_sand_consumption (batch_id);
        CREATE INDEX idx_readings_heat
            ON spectrometer_readings (heat_id, sample_kind);
        CREATE INDEX idx_reading_elements_reading
            ON reading_elements (reading_id);
        CREATE INDEX idx_heat_decisions_heat ON heat_decisions (heat_id);
        CREATE INDEX idx_corrections_heat ON correction_additions (heat_id);
        CREATE INDEX idx_employee_skills_employee
            ON employee_skills (employee_id);
        CREATE INDEX idx_shift_rosters_employee ON shift_rosters (employee_id);
        CREATE INDEX idx_labour_bookings_employee
            ON labour_bookings (employee_id, work_date);
        CREATE INDEX idx_labour_bookings_order ON labour_bookings (order_id);
        CREATE INDEX idx_incidents_status ON incidents (status, severity);
        CREATE INDEX idx_permits_asset ON permits (asset_kind, asset_code);
        CREATE INDEX idx_permits_expiry ON permits (expires_on);
        CREATE INDEX idx_emissions_permit ON emissions_readings (permit_id);
        CREATE INDEX idx_equipment_inspections_due
            ON equipment_inspections (due_on, inspected_on);
        CREATE INDEX idx_customer_returns_customer
            ON customer_returns (customer_id, status);
        CREATE INDEX idx_customer_returns_shipment
            ON customer_returns (shipment_id);
        CREATE INDEX idx_return_lines_return ON return_lines (return_id);
        """,
    ),
)

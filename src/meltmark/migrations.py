"""Append-only schema migrations. Never edit a shipped migration; add the
next number. The store checks contiguity and applies each migration in its
own transaction together with its schema_migrations record."""

MIGRATIONS: tuple[tuple[int, str], ...] = (
    (
        1,
        """
        CREATE TABLE alloys (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL,
            family TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'active',
            melt_temp_c INTEGER,
            pour_temp_c INTEGER,
            created_at TEXT NOT NULL
        );
        CREATE TABLE chemistry (
            alloy_id INTEGER NOT NULL REFERENCES alloys(id),
            element TEXT NOT NULL,
            min_bp INTEGER NOT NULL,
            max_bp INTEGER NOT NULL,
            target_bp INTEGER,
            PRIMARY KEY (alloy_id, element)
        );
        CREATE TABLE customers (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL,
            contact TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL
        );
        CREATE TABLE tooling (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            kind TEXT NOT NULL,
            name TEXT NOT NULL,
            alloy_id INTEGER REFERENCES alloys(id),
            cavities INTEGER NOT NULL DEFAULT 1,
            material TEXT NOT NULL DEFAULT 'other',
            status TEXT NOT NULL DEFAULT 'available',
            created_at TEXT NOT NULL
        );
        CREATE TABLE furnaces (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL,
            kind TEXT NOT NULL,
            capacity_g INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'available',
            lining_heats INTEGER NOT NULL DEFAULT 0,
            lining_limit INTEGER,
            created_at TEXT NOT NULL
        );
        CREATE TABLE orders (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            customer_id INTEGER NOT NULL REFERENCES customers(id),
            alloy_id INTEGER NOT NULL REFERENCES alloys(id),
            tooling_id INTEGER REFERENCES tooling(id),
            part_number TEXT NOT NULL,
            revision TEXT NOT NULL DEFAULT 'A',
            quantity INTEGER NOT NULL,
            casting_weight_g INTEGER NOT NULL,
            unit_price_cents INTEGER NOT NULL,
            due_date TEXT,
            status TEXT NOT NULL DEFAULT 'draft',
            created_at TEXT NOT NULL
        );
        CREATE TABLE heats (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            furnace_id INTEGER NOT NULL REFERENCES furnaces(id),
            alloy_id INTEGER NOT NULL REFERENCES alloys(id),
            status TEXT NOT NULL DEFAULT 'planned',
            poured_g INTEGER,
            good_g INTEGER,
            returns_g INTEGER,
            created_at TEXT NOT NULL
        );
        CREATE TABLE charge_lines (
            id INTEGER PRIMARY KEY,
            heat_id INTEGER NOT NULL REFERENCES heats(id),
            kind TEXT NOT NULL,
            description TEXT NOT NULL,
            mass_g INTEGER NOT NULL,
            cost_cents_per_kg INTEGER NOT NULL DEFAULT 0
        );
        CREATE TABLE audit (
            id INTEGER PRIMARY KEY,
            actor TEXT NOT NULL,
            action TEXT NOT NULL,
            entity TEXT NOT NULL,
            entity_code TEXT NOT NULL,
            detail TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL
        );
        """,
    ),
    (
        2,
        """
        CREATE TABLE molds (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            order_id INTEGER NOT NULL REFERENCES orders(id),
            pattern_id INTEGER REFERENCES tooling(id),
            alloy_id INTEGER NOT NULL REFERENCES alloys(id),
            cavities INTEGER NOT NULL,
            casting_g INTEGER NOT NULL,
            gating_g INTEGER NOT NULL DEFAULT 0,
            riser_g INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'prepared',
            heat_id INTEGER REFERENCES heats(id),
            poured_g INTEGER,
            created_at TEXT NOT NULL,
            poured_at TEXT,
            shakeout_at TEXT
        );
        CREATE TABLE cores (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            mold_id INTEGER NOT NULL REFERENCES molds(id),
            core_box_id INTEGER REFERENCES tooling(id),
            quantity INTEGER NOT NULL,
            sand_g INTEGER NOT NULL,
            binder_g INTEGER NOT NULL,
            binder_kind TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'made',
            created_at TEXT NOT NULL
        );
        """,
    ),
    (
        3,
        """
        CREATE TABLE ladles (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL,
            capacity_g INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'available',
            lining_heats INTEGER NOT NULL DEFAULT 0,
            lining_limit INTEGER,
            preheat_temp_c INTEGER,
            last_preheat_at TEXT,
            created_at TEXT NOT NULL
        );
        CREATE TABLE pours (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            heat_id INTEGER NOT NULL REFERENCES heats(id),
            ladle_id INTEGER NOT NULL REFERENCES ladles(id),
            status TEXT NOT NULL DEFAULT 'open',
            initial_temp_c INTEGER,
            leftover_g INTEGER,
            started_at TEXT NOT NULL,
            finished_at TEXT,
            created_at TEXT NOT NULL
        );
        CREATE TABLE pour_molds (
            pour_id INTEGER NOT NULL REFERENCES pours(id),
            mold_id INTEGER NOT NULL UNIQUE REFERENCES molds(id),
            sequence INTEGER NOT NULL,
            poured_g INTEGER NOT NULL,
            temp_c INTEGER,
            poured_at TEXT NOT NULL,
            PRIMARY KEY (pour_id, mold_id),
            UNIQUE (pour_id, sequence)
        );
        CREATE TABLE pour_readings (
            id INTEGER PRIMARY KEY,
            pour_id INTEGER NOT NULL REFERENCES pours(id),
            mold_id INTEGER REFERENCES molds(id),
            temp_c INTEGER NOT NULL,
            recorded_at TEXT NOT NULL,
            actor TEXT NOT NULL
        );
        CREATE TABLE return_consumptions (
            id INTEGER PRIMARY KEY,
            pour_id INTEGER NOT NULL REFERENCES pours(id),
            heat_id INTEGER NOT NULL REFERENCES heats(id),
            mass_g INTEGER NOT NULL,
            created_at TEXT NOT NULL
        );
        """,
    ),
    (
        4,
        """
        CREATE TABLE lots (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            mold_id INTEGER NOT NULL UNIQUE REFERENCES molds(id),
            order_id INTEGER NOT NULL REFERENCES orders(id),
            heat_id INTEGER REFERENCES heats(id),
            quantity_good INTEGER NOT NULL,
            quantity_scrap INTEGER NOT NULL DEFAULT 0,
            scrap_reason TEXT,
            status TEXT NOT NULL DEFAULT 'in_route',
            created_at TEXT NOT NULL
        );
        CREATE TABLE route_steps (
            id INTEGER PRIMARY KEY,
            lot_id INTEGER NOT NULL REFERENCES lots(id),
            step TEXT NOT NULL,
            sequence INTEGER NOT NULL,
            attempt INTEGER NOT NULL DEFAULT 1,
            status TEXT NOT NULL DEFAULT 'pending',
            operator TEXT,
            started_at TEXT,
            completed_at TEXT,
            duration_minutes INTEGER,
            reason_code TEXT,
            UNIQUE (lot_id, step, attempt)
        );
        """,
    ),
    (
        5,
        """
        ALTER TABLE alloys ADD COLUMN hardness_min_hb INTEGER;
        ALTER TABLE alloys ADD COLUMN hardness_max_hb INTEGER;
        CREATE TABLE treatment_units (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL,
            kind TEXT NOT NULL,
            max_load_g INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'available',
            created_at TEXT NOT NULL
        );
        CREATE TABLE treatment_cycles (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            unit_id INTEGER NOT NULL REFERENCES treatment_units(id),
            lot_id INTEGER NOT NULL REFERENCES lots(id),
            kind TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'planned',
            planned_start TEXT NOT NULL,
            planned_end TEXT NOT NULL,
            actual_start TEXT,
            actual_end TEXT,
            peak_temp_c INTEGER NOT NULL,
            soak_minutes INTEGER NOT NULL,
            load_g INTEGER NOT NULL,
            hardness_hb INTEGER,
            created_at TEXT NOT NULL
        );
        """,
    ),
    (
        6,
        """
        CREATE TABLE inspection_plans (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            part_number TEXT NOT NULL,
            alloy_id INTEGER NOT NULL REFERENCES alloys(id),
            revision INTEGER NOT NULL DEFAULT 1,
            sample_size INTEGER NOT NULL DEFAULT 1,
            status TEXT NOT NULL DEFAULT 'active',
            created_at TEXT NOT NULL
        );
        CREATE TABLE plan_checks (
            id INTEGER PRIMARY KEY,
            plan_id INTEGER NOT NULL REFERENCES inspection_plans(id),
            name TEXT NOT NULL,
            kind TEXT NOT NULL,
            min_value INTEGER,
            max_value INTEGER,
            nominal_value INTEGER,
            UNIQUE (plan_id, name)
        );
        CREATE TABLE inspections (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            lot_id INTEGER NOT NULL REFERENCES lots(id),
            plan_id INTEGER NOT NULL REFERENCES inspection_plans(id),
            status TEXT NOT NULL DEFAULT 'open',
            decision_reason TEXT,
            created_at TEXT NOT NULL,
            decided_at TEXT,
            decided_by TEXT
        );
        CREATE TABLE inspection_results (
            id INTEGER PRIMARY KEY,
            inspection_id INTEGER NOT NULL REFERENCES inspections(id),
            check_id INTEGER NOT NULL REFERENCES plan_checks(id),
            measured_value INTEGER,
            verdict TEXT NOT NULL,
            note TEXT,
            recorded_by TEXT NOT NULL,
            created_at TEXT NOT NULL,
            UNIQUE (inspection_id, check_id)
        );
        CREATE TABLE nonconformances (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            inspection_id INTEGER REFERENCES inspections(id),
            lot_id INTEGER NOT NULL REFERENCES lots(id),
            reason_code TEXT NOT NULL,
            severity TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'open',
            disposition TEXT,
            description TEXT NOT NULL,
            created_at TEXT NOT NULL,
            closed_at TEXT,
            closed_by TEXT,
            closure_note TEXT
        );
        """,
    ),
    (
        7,
        """
        CREATE TABLE material_lots (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            kind TEXT NOT NULL,
            supplier TEXT NOT NULL,
            grade TEXT NOT NULL DEFAULT '',
            alloy_id INTEGER REFERENCES alloys(id),
            received_g INTEGER NOT NULL,
            remaining_g INTEGER NOT NULL,
            cost_cents_per_kg INTEGER NOT NULL DEFAULT 0,
            reorder_g INTEGER NOT NULL DEFAULT 0,
            received_at TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        CREATE TABLE material_chemistry (
            lot_id INTEGER NOT NULL REFERENCES material_lots(id),
            element TEXT NOT NULL,
            bp INTEGER NOT NULL,
            PRIMARY KEY (lot_id, element)
        );
        CREATE TABLE material_consumptions (
            id INTEGER PRIMARY KEY,
            lot_id INTEGER NOT NULL REFERENCES material_lots(id),
            heat_id INTEGER NOT NULL REFERENCES heats(id),
            mass_g INTEGER NOT NULL,
            mode TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        CREATE TABLE material_adjustments (
            id INTEGER PRIMARY KEY,
            lot_id INTEGER NOT NULL REFERENCES material_lots(id),
            delta_g INTEGER NOT NULL,
            reason TEXT NOT NULL,
            actor TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        ALTER TABLE charge_lines ADD COLUMN material_lot_id INTEGER
            REFERENCES material_lots(id);
        """,
    ),
    (
        8,
        """
        CREATE TABLE meter_readings (
            id INTEGER PRIMARY KEY,
            asset_kind TEXT NOT NULL,
            asset_code TEXT NOT NULL,
            reading_milli_kwh INTEGER NOT NULL,
            recorded_at TEXT NOT NULL,
            actor TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        CREATE TABLE energy_entries (
            id INTEGER PRIMARY KEY,
            source_kind TEXT NOT NULL,
            heat_id INTEGER REFERENCES heats(id),
            cycle_id INTEGER REFERENCES treatment_cycles(id),
            asset_kind TEXT NOT NULL,
            asset_code TEXT NOT NULL,
            milli_kwh INTEGER NOT NULL,
            price_cents_per_kwh INTEGER NOT NULL DEFAULT 0,
            recorded_at TEXT NOT NULL,
            created_at TEXT NOT NULL,
            CHECK ((heat_id IS NULL) != (cycle_id IS NULL))
        );
        """,
    ),
    (
        9,
        """
        CREATE TABLE maintenance_plans (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            asset_kind TEXT NOT NULL,
            asset_code TEXT NOT NULL,
            title TEXT NOT NULL,
            interval_days INTEGER,
            interval_heats INTEGER,
            lining_threshold INTEGER,
            baseline_heats INTEGER NOT NULL DEFAULT 0,
            last_done_at TEXT,
            next_due_at TEXT,
            status TEXT NOT NULL DEFAULT 'active',
            created_at TEXT NOT NULL
        );
        CREATE TABLE work_orders (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            plan_id INTEGER REFERENCES maintenance_plans(id),
            asset_kind TEXT NOT NULL,
            asset_code TEXT NOT NULL,
            kind TEXT NOT NULL,
            title TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'open',
            due_at TEXT,
            started_at TEXT,
            completed_at TEXT,
            downtime_minutes INTEGER,
            notes TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL
        );
        CREATE TABLE relining_records (
            id INTEGER PRIMARY KEY,
            work_order_id INTEGER NOT NULL UNIQUE REFERENCES work_orders(id),
            asset_kind TEXT NOT NULL,
            asset_code TEXT NOT NULL,
            previous_heats INTEGER NOT NULL,
            lining_limit INTEGER,
            completed_at TEXT NOT NULL,
            actor TEXT NOT NULL
        );
        """,
    ),
    (
        10,
        """
        CREATE TABLE rate_cards (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL,
            material_cents_per_kg INTEGER NOT NULL,
            energy_milli_kwh_per_kg INTEGER NOT NULL,
            energy_cents_per_kwh INTEGER NOT NULL,
            labour_minutes_per_unit INTEGER NOT NULL,
            labour_cents_per_minute INTEGER NOT NULL,
            overhead_bp INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'active',
            created_at TEXT NOT NULL
        );
        CREATE TABLE quotations (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            customer_id INTEGER NOT NULL REFERENCES customers(id),
            rate_card_id INTEGER REFERENCES rate_cards(id),
            status TEXT NOT NULL DEFAULT 'draft',
            valid_until TEXT NOT NULL,
            lead_time_days INTEGER NOT NULL,
            notes TEXT NOT NULL DEFAULT '',
            decided_at TEXT,
            created_at TEXT NOT NULL
        );
        CREATE TABLE quote_lines (
            id INTEGER PRIMARY KEY,
            quote_id INTEGER NOT NULL REFERENCES quotations(id),
            line_no INTEGER NOT NULL,
            part_number TEXT NOT NULL,
            revision TEXT NOT NULL DEFAULT 'A',
            alloy_id INTEGER NOT NULL REFERENCES alloys(id),
            tooling_id INTEGER REFERENCES tooling(id),
            quantity INTEGER NOT NULL,
            casting_weight_g INTEGER NOT NULL,
            unit_price_cents INTEGER NOT NULL,
            tooling_charge_cents INTEGER NOT NULL DEFAULT 0,
            lead_time_days INTEGER,
            order_id INTEGER REFERENCES orders(id),
            UNIQUE (quote_id, line_no)
        );
        """,
    ),
    (
        11,
        """
        CREATE TABLE suppliers (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL,
            contact TEXT NOT NULL DEFAULT '',
            lead_time_days INTEGER NOT NULL DEFAULT 0,
            payment_terms_days INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'active',
            created_at TEXT NOT NULL
        );
        CREATE TABLE purchase_orders (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            supplier_id INTEGER NOT NULL REFERENCES suppliers(id),
            status TEXT NOT NULL DEFAULT 'draft',
            ordered_at TEXT,
            expected_at TEXT,
            notes TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL
        );
        CREATE TABLE po_lines (
            id INTEGER PRIMARY KEY,
            po_id INTEGER NOT NULL REFERENCES purchase_orders(id),
            line_no INTEGER NOT NULL,
            kind TEXT NOT NULL,
            grade TEXT NOT NULL DEFAULT '',
            alloy_id INTEGER REFERENCES alloys(id),
            quantity_g INTEGER NOT NULL,
            received_g INTEGER NOT NULL DEFAULT 0,
            unit_cost_cents_per_kg INTEGER NOT NULL DEFAULT 0,
            delivery_date TEXT,
            UNIQUE (po_id, line_no)
        );
        CREATE TABLE goods_receipts (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            po_line_id INTEGER NOT NULL REFERENCES po_lines(id),
            material_lot_id INTEGER NOT NULL REFERENCES material_lots(id),
            mass_g INTEGER NOT NULL,
            cert_ref TEXT NOT NULL DEFAULT '',
            received_at TEXT NOT NULL,
            actor TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        ALTER TABLE material_lots ADD COLUMN supplier_id INTEGER REFERENCES suppliers(id);
        ALTER TABLE material_lots ADD COLUMN cert_ref TEXT NOT NULL DEFAULT '';
        """,
    ),
    (
        12,
        """
        CREATE TABLE shipments (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            customer_id INTEGER NOT NULL REFERENCES customers(id),
            status TEXT NOT NULL DEFAULT 'draft',
            carrier TEXT NOT NULL DEFAULT '',
            reference TEXT NOT NULL DEFAULT '',
            dispatched_at TEXT,
            delivered_at TEXT,
            created_at TEXT NOT NULL
        );
        CREATE TABLE shipment_lines (
            id INTEGER PRIMARY KEY,
            shipment_id INTEGER NOT NULL REFERENCES shipments(id),
            lot_id INTEGER NOT NULL REFERENCES lots(id),
            order_id INTEGER NOT NULL REFERENCES orders(id),
            quantity INTEGER NOT NULL,
            unit_weight_g INTEGER NOT NULL,
            packing_g INTEGER NOT NULL DEFAULT 0,
            UNIQUE (shipment_id, lot_id)
        );
        """,
    ),
    (
        13,
        """
        CREATE TABLE invoices (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            customer_id INTEGER NOT NULL REFERENCES customers(id),
            shipment_id INTEGER NOT NULL REFERENCES shipments(id),
            status TEXT NOT NULL DEFAULT 'draft',
            tax_bp INTEGER NOT NULL DEFAULT 0,
            subtotal_cents INTEGER NOT NULL,
            tax_cents INTEGER NOT NULL,
            total_cents INTEGER NOT NULL,
            issued_at TEXT,
            due_date TEXT,
            created_at TEXT NOT NULL
        );
        CREATE TABLE invoice_lines (
            id INTEGER PRIMARY KEY,
            invoice_id INTEGER NOT NULL REFERENCES invoices(id),
            shipment_line_id INTEGER NOT NULL REFERENCES shipment_lines(id),
            quantity INTEGER NOT NULL,
            unit_price_cents INTEGER NOT NULL,
            amount_cents INTEGER NOT NULL,
            tax_cents INTEGER NOT NULL DEFAULT 0
        );
        CREATE TABLE credit_notes (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            customer_id INTEGER NOT NULL REFERENCES customers(id),
            invoice_id INTEGER REFERENCES invoices(id),
            ncr_id INTEGER REFERENCES nonconformances(id),
            return_ref TEXT NOT NULL DEFAULT '',
            amount_cents INTEGER NOT NULL,
            reason TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'issued',
            created_at TEXT NOT NULL
        );
        CREATE TABLE payments (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            customer_id INTEGER NOT NULL REFERENCES customers(id),
            amount_cents INTEGER NOT NULL,
            method TEXT NOT NULL DEFAULT 'bank_transfer',
            reference TEXT NOT NULL DEFAULT '',
            received_at TEXT NOT NULL,
            created_at TEXT NOT NULL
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
        """
        CREATE TABLE schedule_entries (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            kind TEXT NOT NULL,
            asset_kind TEXT NOT NULL,
            asset_code TEXT NOT NULL,
            heat_id INTEGER REFERENCES heats(id),
            cycle_id INTEGER REFERENCES treatment_cycles(id),
            work_order_id INTEGER REFERENCES work_orders(id),
            title TEXT NOT NULL DEFAULT '',
            starts_at TEXT NOT NULL,
            ends_at TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'planned',
            created_at TEXT NOT NULL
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
            created_at TEXT NOT NULL
        );
        """,
    ),
    (
        15,
        """
        CREATE TABLE scrap_events (
            id INTEGER PRIMARY KEY,
            lot_id INTEGER NOT NULL REFERENCES lots(id),
            quantity INTEGER NOT NULL,
            reason_code TEXT NOT NULL,
            step TEXT NOT NULL DEFAULT '',
            actor TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        """,
    ),
    (
        16,
        """
        CREATE TABLE sand_batches (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL, kind TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'active',
            stock_g INTEGER NOT NULL DEFAULT 0,
            cost_cents_per_kg INTEGER NOT NULL DEFAULT 0,
            moisture_min_bp INTEGER NOT NULL, moisture_max_bp INTEGER NOT NULL,
            permeability_min INTEGER NOT NULL, permeability_max INTEGER NOT NULL,
            green_strength_min_dkpa INTEGER NOT NULL,
            green_strength_max_dkpa INTEGER NOT NULL,
            clay_min_bp INTEGER NOT NULL, clay_max_bp INTEGER NOT NULL,
            created_at TEXT NOT NULL
        );
        CREATE TABLE sand_tests (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            batch_id INTEGER NOT NULL REFERENCES sand_batches(id),
            moisture_bp INTEGER NOT NULL, permeability INTEGER NOT NULL,
            green_strength_dkpa INTEGER NOT NULL, clay_bp INTEGER NOT NULL,
            verdict TEXT NOT NULL, tested_at TEXT NOT NULL,
            actor TEXT NOT NULL, notes TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL
        );
        CREATE TABLE sand_events (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            batch_id INTEGER NOT NULL REFERENCES sand_batches(id),
            kind TEXT NOT NULL, mass_g INTEGER NOT NULL,
            mold_id INTEGER REFERENCES molds(id),
            actor TEXT NOT NULL, notes TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL
        );
        CREATE TABLE mold_sand_consumption (
            id INTEGER PRIMARY KEY,
            mold_id INTEGER NOT NULL UNIQUE REFERENCES molds(id),
            batch_id INTEGER NOT NULL REFERENCES sand_batches(id),
            mass_g INTEGER NOT NULL, cost_milli_cents INTEGER NOT NULL,
            test_code TEXT NOT NULL DEFAULT '',
            actor TEXT NOT NULL, created_at TEXT NOT NULL
        );
        """,
    ),
    (
        17,
        """
        CREATE TABLE spectrometer_readings (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            heat_id INTEGER NOT NULL REFERENCES heats(id),
            sample_kind TEXT NOT NULL, taken_at TEXT NOT NULL,
            actor TEXT NOT NULL, notes TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL
        );
        CREATE TABLE reading_elements (
            id INTEGER PRIMARY KEY,
            reading_id INTEGER NOT NULL REFERENCES spectrometer_readings(id),
            element TEXT NOT NULL, ppm INTEGER NOT NULL,
            UNIQUE (reading_id, element)
        );
        CREATE TABLE heat_decisions (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            heat_id INTEGER NOT NULL REFERENCES heats(id),
            reading_id INTEGER REFERENCES spectrometer_readings(id),
            decision TEXT NOT NULL, reason TEXT NOT NULL DEFAULT '',
            actor TEXT NOT NULL, created_at TEXT NOT NULL
        );
        CREATE TABLE correction_additions (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            heat_id INTEGER NOT NULL REFERENCES heats(id),
            element TEXT NOT NULL, grams INTEGER NOT NULL,
            grade_bp INTEGER NOT NULL, recovery_bp INTEGER NOT NULL,
            predicted_ppm INTEGER NOT NULL,
            actor TEXT NOT NULL, created_at TEXT NOT NULL
        );
        """,
    ),
    (
        18,
        """
        CREATE TABLE employees (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL, role TEXT NOT NULL,
            rate_cents_per_minute INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'active', hired_on TEXT,
            created_at TEXT NOT NULL
        );
        CREATE TABLE employee_skills (
            id INTEGER PRIMARY KEY,
            employee_id INTEGER NOT NULL REFERENCES employees(id),
            skill TEXT NOT NULL, level INTEGER NOT NULL DEFAULT 1,
            certified_until TEXT, UNIQUE (employee_id, skill)
        );
        CREATE TABLE shifts (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL, start_minute INTEGER NOT NULL,
            end_minute INTEGER NOT NULL, created_at TEXT NOT NULL
        );
        CREATE TABLE shift_rosters (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            employee_id INTEGER NOT NULL REFERENCES employees(id),
            shift_id INTEGER NOT NULL REFERENCES shifts(id),
            work_date TEXT NOT NULL,
            UNIQUE (employee_id, shift_id, work_date)
        );
        CREATE TABLE labour_bookings (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            employee_id INTEGER NOT NULL REFERENCES employees(id),
            target_kind TEXT NOT NULL,
            heat_id INTEGER REFERENCES heats(id),
            order_id INTEGER REFERENCES orders(id),
            work_order_id INTEGER REFERENCES work_orders(id),
            lot_id INTEGER REFERENCES lots(id), step TEXT NOT NULL DEFAULT '',
            work_date TEXT NOT NULL, minutes INTEGER NOT NULL,
            regular_minutes INTEGER NOT NULL, overtime_minutes INTEGER NOT NULL,
            rate_cents_per_minute INTEGER NOT NULL,
            cost_milli_cents INTEGER NOT NULL,
            actor TEXT NOT NULL, created_at TEXT NOT NULL
        );
        """,
    ),
    (
        19,
        """
        CREATE TABLE incidents (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            kind TEXT NOT NULL, severity TEXT NOT NULL,
            occurred_at TEXT NOT NULL, location TEXT NOT NULL DEFAULT '',
            description TEXT NOT NULL, employee_code TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'open',
            corrective_action TEXT NOT NULL DEFAULT '',
            actor TEXT NOT NULL, closed_at TEXT, created_at TEXT NOT NULL
        );
        CREATE TABLE permits (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL, kind TEXT NOT NULL,
            issuer TEXT NOT NULL DEFAULT '',
            valid_from TEXT NOT NULL, expires_on TEXT NOT NULL,
            asset_kind TEXT NOT NULL DEFAULT '', asset_code TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'active', created_at TEXT NOT NULL
        );
        CREATE TABLE emissions_readings (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            permit_id INTEGER REFERENCES permits(id),
            pollutant TEXT NOT NULL, measured_milli INTEGER NOT NULL,
            limit_milli INTEGER NOT NULL, unit TEXT NOT NULL DEFAULT 'mg/m3',
            verdict TEXT NOT NULL, taken_at TEXT NOT NULL,
            actor TEXT NOT NULL, created_at TEXT NOT NULL
        );
        CREATE TABLE equipment_inspections (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            equipment_kind TEXT NOT NULL, equipment_code TEXT NOT NULL,
            due_on TEXT NOT NULL, inspected_on TEXT,
            result TEXT, inspector TEXT NOT NULL DEFAULT '',
            notes TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL
        );
        """,
    ),
    (
        20,
        """
        CREATE TABLE customer_returns (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            customer_id INTEGER NOT NULL REFERENCES customers(id),
            shipment_id INTEGER NOT NULL REFERENCES shipments(id),
            invoice_id INTEGER REFERENCES invoices(id),
            status TEXT NOT NULL DEFAULT 'authorised',
            reason_code TEXT NOT NULL, notes TEXT NOT NULL DEFAULT '',
            received_at TEXT, actor TEXT NOT NULL, created_at TEXT NOT NULL
        );
        CREATE TABLE return_lines (
            id INTEGER PRIMARY KEY,
            return_id INTEGER NOT NULL REFERENCES customer_returns(id),
            shipment_line_id INTEGER NOT NULL REFERENCES shipment_lines(id),
            quantity INTEGER NOT NULL, received_quantity INTEGER,
            disposition TEXT NOT NULL DEFAULT 'pending',
            credit_note_id INTEGER REFERENCES credit_notes(id),
            notes TEXT NOT NULL DEFAULT '',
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
    (
        22,
        """
        CREATE TABLE tooling_profiles (
            tooling_id INTEGER PRIMARY KEY REFERENCES tooling(id),
            storage_location TEXT NOT NULL DEFAULT '',
            purchase_cost_cents INTEGER NOT NULL DEFAULT 0,
            expected_castings INTEGER, acquired_on TEXT,
            notes TEXT NOT NULL DEFAULT '');
        CREATE TABLE tooling_inspections (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            tooling_id INTEGER NOT NULL REFERENCES tooling(id),
            kind TEXT NOT NULL, result TEXT NOT NULL,
            inspected_on TEXT NOT NULL, next_due_on TEXT,
            inspector TEXT NOT NULL DEFAULT '',
            notes TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL);
        CREATE TABLE tooling_repairs (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            tooling_id INTEGER NOT NULL REFERENCES tooling(id),
            description TEXT NOT NULL, cost_cents INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'open', started_on TEXT NOT NULL,
            completed_on TEXT, vendor TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL);
        CREATE TABLE tooling_dimensions (
            id INTEGER PRIMARY KEY,
            tooling_id INTEGER NOT NULL REFERENCES tooling(id),
            name TEXT NOT NULL, nominal_um INTEGER NOT NULL,
            tolerance_um INTEGER NOT NULL, UNIQUE (tooling_id, name));
        CREATE TABLE tooling_dimension_readings (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            dimension_id INTEGER NOT NULL REFERENCES tooling_dimensions(id),
            measured_um INTEGER NOT NULL, verdict TEXT NOT NULL,
            measured_on TEXT NOT NULL, actor TEXT NOT NULL,
            created_at TEXT NOT NULL);
        CREATE TABLE tooling_usage (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            tooling_id INTEGER NOT NULL REFERENCES tooling(id),
            mold_id INTEGER REFERENCES molds(id),
            castings INTEGER NOT NULL, used_on TEXT NOT NULL,
            actor TEXT NOT NULL, notes TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL);
        CREATE INDEX idx_tooling_inspections_tool
            ON tooling_inspections (tooling_id, inspected_on);
        CREATE INDEX idx_tooling_repairs_tool ON tooling_repairs (tooling_id, status);
        CREATE INDEX idx_tooling_dimensions_tool ON tooling_dimensions (tooling_id);
        CREATE INDEX idx_tooling_readings_dim
            ON tooling_dimension_readings (dimension_id, measured_on);
        CREATE INDEX idx_tooling_usage_tool ON tooling_usage (tooling_id, used_on);
        """,
    ),
    (
        23,
        """
        CREATE TABLE core_machines (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL, kind TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'available',
            capacity_per_hour INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL);
        CREATE TABLE core_recipes (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL, binder_kind TEXT NOT NULL,
            binder_bp INTEGER NOT NULL, moisture_bp INTEGER NOT NULL DEFAULT 0,
            cure_temp_c INTEGER, cure_minutes INTEGER,
            status TEXT NOT NULL DEFAULT 'active', created_at TEXT NOT NULL);
        CREATE TABLE core_production (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            machine_id INTEGER REFERENCES core_machines(id),
            recipe_id INTEGER REFERENCES core_recipes(id),
            core_box_id INTEGER REFERENCES tooling(id),
            part_number TEXT NOT NULL, quantity_good INTEGER NOT NULL,
            quantity_scrap INTEGER NOT NULL DEFAULT 0,
            sand_g INTEGER NOT NULL DEFAULT 0,
            produced_on TEXT NOT NULL, actor TEXT NOT NULL,
            created_at TEXT NOT NULL);
        CREATE TABLE core_defects (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            production_id INTEGER NOT NULL REFERENCES core_production(id),
            reason TEXT NOT NULL, quantity INTEGER NOT NULL,
            notes TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL);
        CREATE TABLE core_issues (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            part_number TEXT NOT NULL,
            mold_id INTEGER NOT NULL REFERENCES molds(id),
            quantity INTEGER NOT NULL, issued_on TEXT NOT NULL,
            actor TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE TABLE core_assembly_checks (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            mold_id INTEGER NOT NULL REFERENCES molds(id),
            part_number TEXT NOT NULL DEFAULT '',
            required_cores INTEGER NOT NULL, found_cores INTEGER NOT NULL,
            verdict TEXT NOT NULL, checked_on TEXT NOT NULL,
            actor TEXT NOT NULL, notes TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL);
        CREATE INDEX idx_core_production_part
            ON core_production (part_number, produced_on);
        CREATE INDEX idx_core_production_machine ON core_production (machine_id);
        CREATE INDEX idx_core_defects_production ON core_defects (production_id);
        CREATE INDEX idx_core_issues_part ON core_issues (part_number, issued_on);
        CREATE INDEX idx_core_issues_mold ON core_issues (mold_id);
        CREATE INDEX idx_core_checks_mold ON core_assembly_checks (mold_id, checked_on);
        """,
    ),
    (
        24,
        """
        CREATE TABLE refractory_materials (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL, kind TEXT NOT NULL,
            cost_cents_per_kg INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'active', created_at TEXT NOT NULL);
        CREATE TABLE furnace_campaigns (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            furnace_id INTEGER NOT NULL REFERENCES furnaces(id),
            status TEXT NOT NULL DEFAULT 'active',
            started_on TEXT NOT NULL, ended_on TEXT, end_reason TEXT,
            start_lining_heats INTEGER NOT NULL DEFAULT 0,
            end_lining_heats INTEGER, heat_limit INTEGER,
            min_thickness_tenth_mm INTEGER, max_days INTEGER,
            notes TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL);
        CREATE TABLE refractory_consumption (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            campaign_id INTEGER NOT NULL REFERENCES furnace_campaigns(id),
            material_id INTEGER NOT NULL REFERENCES refractory_materials(id),
            use_kind TEXT NOT NULL, mass_g INTEGER NOT NULL,
            cost_cents INTEGER NOT NULL, used_on TEXT NOT NULL,
            actor TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE TABLE lining_readings (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            campaign_id INTEGER NOT NULL REFERENCES furnace_campaigns(id),
            location TEXT NOT NULL, thickness_tenth_mm INTEGER NOT NULL,
            measured_on TEXT NOT NULL, actor TEXT NOT NULL,
            notes TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL);
        CREATE TABLE power_readings (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            furnace_id INTEGER NOT NULL REFERENCES furnaces(id),
            heat_id INTEGER REFERENCES heats(id), kind TEXT NOT NULL,
            voltage_v INTEGER, current_tenth_a INTEGER,
            power_tenth_kw INTEGER, frequency_hz INTEGER,
            recorded_at TEXT NOT NULL, actor TEXT NOT NULL,
            notes TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL);
        CREATE INDEX idx_campaigns_furnace ON furnace_campaigns (furnace_id, status);
        CREATE INDEX idx_refractory_use_campaign
            ON refractory_consumption (campaign_id, used_on);
        CREATE INDEX idx_lining_readings_campaign
            ON lining_readings (campaign_id, measured_on);
        CREATE INDEX idx_power_readings_furnace
            ON power_readings (furnace_id, recorded_at);
        """,
    ),
    (
        25,
        """
        CREATE TABLE spc_series (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL, kind TEXT NOT NULL,
            alloy_id INTEGER REFERENCES alloys(id),
            part_number TEXT NOT NULL DEFAULT '',
            unit TEXT NOT NULL DEFAULT '',
            lsl_milli INTEGER, usl_milli INTEGER, target_milli INTEGER,
            created_at TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'active');
        CREATE TABLE spc_points (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            series_id INTEGER NOT NULL REFERENCES spc_series(id),
            value_milli INTEGER NOT NULL, measured_at TEXT NOT NULL,
            source_ref TEXT NOT NULL DEFAULT '', actor TEXT NOT NULL,
            created_at TEXT NOT NULL);
        CREATE INDEX idx_spc_points_series ON spc_points (series_id, measured_at);
        CREATE INDEX idx_spc_series_alloy ON spc_series (alloy_id, kind);
        CREATE INDEX idx_spc_series_part ON spc_series (part_number, kind);
        """,
    ),
    (
        26,
        """
        CREATE TABLE count_sessions (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            kind TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'scheduled',
            scheduled_on TEXT NOT NULL, counted_by TEXT NOT NULL DEFAULT '',
            notes TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL,
            closed_at TEXT);
        CREATE TABLE count_lines (
            id INTEGER PRIMARY KEY,
            session_id INTEGER NOT NULL REFERENCES count_sessions(id),
            item_kind TEXT NOT NULL, item_code TEXT NOT NULL,
            expected_qty INTEGER NOT NULL, counted_qty INTEGER,
            unit TEXT NOT NULL DEFAULT 'count',
            status TEXT NOT NULL DEFAULT 'pending',
            investigation TEXT NOT NULL DEFAULT '',
            approved_by TEXT NOT NULL DEFAULT '',
            UNIQUE (session_id, item_kind, item_code));
        CREATE TABLE inventory_adjustments (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            item_kind TEXT NOT NULL, item_code TEXT NOT NULL,
            delta_qty INTEGER NOT NULL, reason TEXT NOT NULL,
            approved_by TEXT NOT NULL, actor TEXT NOT NULL,
            created_at TEXT NOT NULL);
        CREATE INDEX idx_count_lines_session ON count_lines (session_id, status);
        CREATE INDEX idx_inventory_adjustments_item
            ON inventory_adjustments (item_kind, item_code);
        """,
    ),
    (
        27,
        """
        CREATE TABLE standard_costs (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            part_number TEXT NOT NULL,
            alloy_id INTEGER REFERENCES alloys(id),
            material_cents INTEGER NOT NULL DEFAULT 0,
            sand_cents INTEGER NOT NULL DEFAULT 0,
            lab_cents INTEGER NOT NULL DEFAULT 0,
            labour_cents INTEGER NOT NULL DEFAULT 0,
            energy_cents INTEGER NOT NULL DEFAULT 0,
            tooling_cents INTEGER NOT NULL DEFAULT 0,
            overhead_bp INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'active', created_at TEXT NOT NULL);
        CREATE TABLE cost_rates (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            lab_reading_cents INTEGER NOT NULL DEFAULT 0,
            overhead_bp INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'active', created_at TEXT NOT NULL);
        CREATE INDEX idx_standard_costs_part
            ON standard_costs (part_number, status);
        """,
    ),
    (
        28,
        """
        CREATE TABLE count_schedules (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            item_kind TEXT NOT NULL, interval_days INTEGER NOT NULL,
            next_due_on TEXT NOT NULL, last_session_code TEXT,
            status TEXT NOT NULL DEFAULT 'active',
            actor TEXT NOT NULL, notes TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL);
        CREATE INDEX idx_count_schedules_due
            ON count_schedules (status, next_due_on);
        """,
    ),
    (
        29,
        """
        CREATE TABLE part_revisions (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            part_number TEXT NOT NULL, revision TEXT NOT NULL,
            description TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'draft',
            effective_from TEXT, effective_to TEXT,
            serial_cut_in TEXT NOT NULL DEFAULT '',
            superseded_by TEXT NOT NULL DEFAULT '',
            actor TEXT NOT NULL, created_at TEXT NOT NULL,
            UNIQUE (part_number, revision));
        CREATE TABLE engineering_changes (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            kind TEXT NOT NULL DEFAULT 'request',
            title TEXT NOT NULL, part_number TEXT NOT NULL,
            from_revision TEXT NOT NULL DEFAULT '',
            to_revision TEXT NOT NULL,
            reason TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'draft',
            requested_by TEXT NOT NULL, approved_by TEXT NOT NULL DEFAULT '',
            decision_reason TEXT NOT NULL DEFAULT '',
            effective_from TEXT, serial_cut_in TEXT NOT NULL DEFAULT '',
            decided_at TEXT, implemented_at TEXT,
            actor TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE TABLE change_impacts (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            change_id INTEGER NOT NULL REFERENCES engineering_changes(id),
            area TEXT NOT NULL, detail TEXT NOT NULL,
            disposition TEXT NOT NULL DEFAULT 'none',
            owner TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'open',
            completed_by TEXT NOT NULL DEFAULT '', completed_at TEXT,
            actor TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE INDEX idx_part_revisions_part
            ON part_revisions (part_number, status);
        CREATE INDEX idx_changes_part
            ON engineering_changes (part_number, status);
        CREATE INDEX idx_change_impacts_change
            ON change_impacts (change_id, status);
        """,
    ),
    (
        30,
        """
        CREATE TABLE warehouse_bins (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            zone TEXT NOT NULL DEFAULT '', aisle TEXT NOT NULL DEFAULT '',
            level INTEGER NOT NULL DEFAULT 0,
            capacity_units INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'active',
            actor TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE TABLE finished_stock (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            lot_id INTEGER REFERENCES lots(id),
            part_number TEXT NOT NULL, revision TEXT NOT NULL DEFAULT '',
            bin_id INTEGER NOT NULL REFERENCES warehouse_bins(id),
            quantity INTEGER NOT NULL,
            unit_cost_cents INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'available',
            received_on TEXT NOT NULL,
            actor TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE TABLE stock_movements (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            stock_id INTEGER NOT NULL REFERENCES finished_stock(id),
            kind TEXT NOT NULL, quantity INTEGER NOT NULL,
            from_bin TEXT NOT NULL DEFAULT '', to_bin TEXT NOT NULL DEFAULT '',
            shipment_code TEXT NOT NULL DEFAULT '',
            notes TEXT NOT NULL DEFAULT '',
            actor TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE TABLE dispatch_staging (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            shipment_id INTEGER NOT NULL REFERENCES shipments(id),
            stock_id INTEGER NOT NULL REFERENCES finished_stock(id),
            quantity INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'staged',
            staged_on TEXT NOT NULL, dispatched_at TEXT,
            actor TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE INDEX idx_stock_bin ON finished_stock (bin_id, status);
        CREATE INDEX idx_stock_part ON finished_stock (part_number, revision);
        CREATE INDEX idx_movements_stock ON stock_movements (stock_id, created_at);
        CREATE INDEX idx_staging_shipment ON dispatch_staging (shipment_id, status);
        """,
    ),
    (
        31,
        """
        CREATE TABLE instruments (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL, kind TEXT NOT NULL,
            serial TEXT NOT NULL DEFAULT '',
            location TEXT NOT NULL DEFAULT '',
            unit TEXT NOT NULL DEFAULT '',
            tolerance_milli INTEGER NOT NULL,
            interval_days INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'active',
            last_calibrated_on TEXT, next_due_on TEXT,
            actor TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE TABLE calibrations (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            instrument_id INTEGER NOT NULL REFERENCES instruments(id),
            calibrated_on TEXT NOT NULL, due_on TEXT NOT NULL,
            reference_milli INTEGER NOT NULL,
            as_found_milli INTEGER NOT NULL,
            as_left_milli INTEGER NOT NULL,
            verdict TEXT NOT NULL,
            provider TEXT NOT NULL DEFAULT '',
            certificate TEXT NOT NULL DEFAULT '',
            notes TEXT NOT NULL DEFAULT '',
            actor TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE INDEX idx_instruments_due ON instruments (status, next_due_on);
        CREATE INDEX idx_calibrations_instrument
            ON calibrations (instrument_id, calibrated_on);
        """,
    ),
    (
        32,
        """
        CREATE TABLE supplier_audits (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            supplier_id INTEGER NOT NULL REFERENCES suppliers(id),
            audited_on TEXT NOT NULL, auditor TEXT NOT NULL DEFAULT '',
            score_bp INTEGER NOT NULL, result TEXT NOT NULL,
            findings TEXT NOT NULL DEFAULT '', next_due_on TEXT,
            actor TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE TABLE supplier_approvals (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            supplier_id INTEGER NOT NULL REFERENCES suppliers(id),
            scope TEXT NOT NULL DEFAULT 'all',
            status TEXT NOT NULL DEFAULT 'approved',
            approved_on TEXT NOT NULL, expires_on TEXT,
            approved_by TEXT NOT NULL DEFAULT '',
            reason TEXT NOT NULL DEFAULT '',
            actor TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE TABLE supplier_corrective_actions (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            supplier_id INTEGER NOT NULL REFERENCES suppliers(id),
            title TEXT NOT NULL, issue TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'open',
            opened_on TEXT NOT NULL, due_on TEXT,
            owner TEXT NOT NULL DEFAULT '',
            containment TEXT NOT NULL DEFAULT '',
            root_cause TEXT NOT NULL DEFAULT '',
            action TEXT NOT NULL DEFAULT '',
            verification TEXT NOT NULL DEFAULT '',
            closed_on TEXT, actor TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE INDEX idx_supplier_audits_supplier
            ON supplier_audits (supplier_id, audited_on);
        CREATE INDEX idx_supplier_approvals_supplier
            ON supplier_approvals (supplier_id, status);
        CREATE INDEX idx_corrective_supplier
            ON supplier_corrective_actions (supplier_id, status);
        """,
    ),
    (
        33,
        """
        CREATE TABLE training_courses (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            title TEXT NOT NULL, skill TEXT NOT NULL,
            validity_days INTEGER NOT NULL,
            provider TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'active',
            actor TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE TABLE training_records (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            employee_id INTEGER NOT NULL REFERENCES employees(id),
            course_id INTEGER NOT NULL REFERENCES training_courses(id),
            completed_on TEXT NOT NULL, expires_on TEXT,
            result TEXT NOT NULL DEFAULT 'pass',
            score_bp INTEGER, trainer TEXT NOT NULL DEFAULT '',
            actor TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE TABLE competency_requirements (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            operation TEXT NOT NULL,
            course_id INTEGER NOT NULL REFERENCES training_courses(id),
            status TEXT NOT NULL DEFAULT 'active',
            actor TEXT NOT NULL, created_at TEXT NOT NULL,
            UNIQUE (operation, course_id));
        CREATE INDEX idx_training_records_employee
            ON training_records (employee_id, expires_on);
        CREATE INDEX idx_training_records_course
            ON training_records (course_id, completed_on);
        CREATE INDEX idx_competency_operation
            ON competency_requirements (operation, status);
        """,
    ),
    (
        34,
        """
        CREATE TABLE controlled_documents (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            document_number TEXT NOT NULL, revision TEXT NOT NULL,
            title TEXT NOT NULL, kind TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'draft',
            owner TEXT NOT NULL DEFAULT '',
            effective_from TEXT, review_due_on TEXT,
            actor TEXT NOT NULL, created_at TEXT NOT NULL,
            UNIQUE (document_number, revision));
        CREATE TABLE document_approvals (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            document_id INTEGER NOT NULL REFERENCES controlled_documents(id),
            approver TEXT NOT NULL, decision TEXT NOT NULL,
            decided_on TEXT NOT NULL, notes TEXT NOT NULL DEFAULT '',
            actor TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE TABLE document_links (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            document_id INTEGER NOT NULL REFERENCES controlled_documents(id),
            link_kind TEXT NOT NULL, link_ref TEXT NOT NULL,
            actor TEXT NOT NULL, created_at TEXT NOT NULL,
            UNIQUE (document_id, link_kind, link_ref));
        CREATE TABLE document_usage (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            document_id INTEGER NOT NULL REFERENCES controlled_documents(id),
            used_by TEXT NOT NULL, used_on TEXT NOT NULL,
            context TEXT NOT NULL DEFAULT '',
            actor TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE INDEX idx_documents_number
            ON controlled_documents (document_number, status);
        CREATE INDEX idx_document_links_ref
            ON document_links (link_kind, link_ref);
        CREATE INDEX idx_document_usage_document
            ON document_usage (document_id, used_on);
        """,
    ),
    (
        35,
        """
        CREATE TABLE waste_records (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            stream TEXT NOT NULL, quantity_g INTEGER NOT NULL,
            disposal_method TEXT NOT NULL,
            disposal_cost_cents INTEGER NOT NULL DEFAULT 0,
            contractor TEXT NOT NULL DEFAULT '',
            manifest_ref TEXT NOT NULL DEFAULT '',
            recorded_on TEXT NOT NULL,
            actor TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE TABLE utility_readings (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            utility TEXT NOT NULL, quantity_milli INTEGER NOT NULL,
            unit TEXT NOT NULL, period_start TEXT NOT NULL,
            period_end TEXT NOT NULL,
            cost_cents INTEGER NOT NULL DEFAULT 0,
            meter TEXT NOT NULL DEFAULT '',
            actor TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE TABLE environmental_targets (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            metric TEXT NOT NULL, limit_milli INTEGER NOT NULL,
            unit TEXT NOT NULL DEFAULT '',
            period TEXT NOT NULL DEFAULT 'monthly',
            actor TEXT NOT NULL, created_at TEXT NOT NULL,
            UNIQUE (metric, period));
        CREATE INDEX idx_waste_records_stream
            ON waste_records (stream, recorded_on);
        CREATE INDEX idx_utility_readings_period
            ON utility_readings (utility, period_start, period_end);
        """,
    ),
    (
        36,
        """
        CREATE TABLE recall_drills (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            scope_kind TEXT NOT NULL, scope_ref TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'open',
            started_at TEXT NOT NULL, completed_at TEXT,
            affected_customers INTEGER NOT NULL DEFAULT 0,
            quantity_shipped INTEGER NOT NULL DEFAULT 0,
            quantity_stocked INTEGER NOT NULL DEFAULT 0,
            quantity_unaccounted INTEGER NOT NULL DEFAULT 0,
            findings TEXT NOT NULL DEFAULT '',
            actor TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE INDEX idx_recall_drills_scope
            ON recall_drills (scope_kind, scope_ref);
        """,
    ),
    (
        37,
        """
        CREATE TABLE fmea_studies (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            part_number TEXT NOT NULL, revision TEXT NOT NULL DEFAULT '',
            title TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'draft',
            owner TEXT NOT NULL DEFAULT '', approved_by TEXT NOT NULL DEFAULT '',
            approved_on TEXT, actor TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE TABLE fmea_items (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            study_id INTEGER NOT NULL REFERENCES fmea_studies(id),
            process_step TEXT NOT NULL, failure_mode TEXT NOT NULL,
            effect TEXT NOT NULL, cause TEXT NOT NULL,
            prevention_control TEXT NOT NULL DEFAULT '',
            detection_control TEXT NOT NULL DEFAULT '',
            severity INTEGER NOT NULL, occurrence INTEGER NOT NULL,
            detection INTEGER NOT NULL,
            recommended_action TEXT NOT NULL DEFAULT '',
            action_owner TEXT NOT NULL DEFAULT '', action_due_on TEXT,
            action_status TEXT NOT NULL DEFAULT 'open',
            revised_severity INTEGER, revised_occurrence INTEGER,
            revised_detection INTEGER, actor TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE TABLE control_plans (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE, part_number TEXT NOT NULL,
            revision TEXT NOT NULL DEFAULT '', title TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'draft', owner TEXT NOT NULL DEFAULT '',
            approved_by TEXT NOT NULL DEFAULT '', approved_on TEXT,
            actor TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE TABLE control_plan_lines (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            plan_id INTEGER NOT NULL REFERENCES control_plans(id),
            process_step TEXT NOT NULL, characteristic TEXT NOT NULL,
            specification TEXT NOT NULL, method TEXT NOT NULL,
            sample_size INTEGER NOT NULL DEFAULT 1,
            frequency TEXT NOT NULL DEFAULT '',
            reaction_plan TEXT NOT NULL DEFAULT 'stop_and_contain',
            fmea_item_id INTEGER REFERENCES fmea_items(id),
            actor TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE INDEX idx_fmea_items_study ON fmea_items (study_id, severity);
        CREATE INDEX idx_control_lines_plan ON control_plan_lines (plan_id);
        """,
    ),
    (
        38,
        """
        CREATE TABLE pack_specs (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE, part_number TEXT NOT NULL,
            customer_code TEXT NOT NULL DEFAULT '', kind TEXT NOT NULL,
            units_per_pack INTEGER NOT NULL, tare_g INTEGER NOT NULL DEFAULT 0,
            max_gross_g INTEGER NOT NULL DEFAULT 0, label_template TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'active', actor TEXT NOT NULL,
            created_at TEXT NOT NULL);
        CREATE TABLE packed_units (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE, spec_id INTEGER NOT NULL
                REFERENCES pack_specs(id), lot_id INTEGER REFERENCES lots(id),
            quantity INTEGER NOT NULL, gross_g INTEGER NOT NULL DEFAULT 0,
            label_serial TEXT NOT NULL UNIQUE, status TEXT NOT NULL DEFAULT 'open',
            packed_on TEXT NOT NULL, shipment_code TEXT NOT NULL DEFAULT '',
            actor TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE TABLE label_checks (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE, packed_unit_id INTEGER
                NOT NULL REFERENCES packed_units(id), result TEXT NOT NULL,
            scanned_serial TEXT NOT NULL DEFAULT '', checked_by TEXT NOT NULL DEFAULT '',
            checked_on TEXT NOT NULL, notes TEXT NOT NULL DEFAULT '',
            actor TEXT NOT NULL, created_at TEXT NOT NULL
        );
        CREATE INDEX idx_packed_units_lot ON packed_units (lot_id, status);
        CREATE INDEX idx_label_checks_unit ON label_checks (packed_unit_id, result);
        """,
    ),
    (
        39,
        """
        CREATE TABLE internal_audits (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE, area TEXT NOT NULL,
            title TEXT NOT NULL, auditor TEXT NOT NULL, auditee TEXT NOT NULL DEFAULT '',
            scheduled_on TEXT NOT NULL, completed_on TEXT,
            status TEXT NOT NULL DEFAULT 'scheduled', scope TEXT NOT NULL DEFAULT '',
            actor TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE TABLE audit_findings (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            audit_id INTEGER NOT NULL REFERENCES internal_audits(id),
            grade TEXT NOT NULL, clause TEXT NOT NULL DEFAULT '',
            description TEXT NOT NULL, evidence TEXT NOT NULL DEFAULT '',
            action TEXT NOT NULL DEFAULT '', owner TEXT NOT NULL DEFAULT '',
            due_on TEXT, status TEXT NOT NULL DEFAULT 'open',
            verified_by TEXT NOT NULL DEFAULT '', verified_on TEXT,
            actor TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE INDEX idx_internal_audits_area ON internal_audits (area, scheduled_on);
        CREATE INDEX idx_audit_findings_audit ON audit_findings (audit_id, status);
        """,
    ),
    (
        40,
        """
        CREATE TABLE msa_studies (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            instrument_code TEXT NOT NULL, characteristic TEXT NOT NULL,
            kind TEXT NOT NULL DEFAULT 'gage_rr',
            tolerance_milli INTEGER NOT NULL, unit TEXT NOT NULL DEFAULT '',
            studied_on TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'open',
            verdict TEXT, grr_bp INTEGER,
            actor TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE TABLE msa_readings (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            study_id INTEGER NOT NULL REFERENCES msa_studies(id),
            part_ref TEXT NOT NULL, operator TEXT NOT NULL,
            trial INTEGER NOT NULL, reading_milli INTEGER NOT NULL,
            actor TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE INDEX idx_msa_readings_study ON msa_readings (study_id, part_ref);
        """,
    ),
    (
        41,
        """
        CREATE TABLE ppap_submissions (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            part_number TEXT NOT NULL, revision TEXT NOT NULL DEFAULT '',
            customer_code TEXT NOT NULL, level INTEGER NOT NULL DEFAULT 3,
            reason TEXT NOT NULL DEFAULT '', submitted_on TEXT,
            disposition TEXT NOT NULL DEFAULT 'draft',
            disposition_by TEXT NOT NULL DEFAULT '', disposition_on TEXT,
            interim_until TEXT, notes TEXT NOT NULL DEFAULT '',
            actor TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE TABLE ppap_elements (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            submission_id INTEGER NOT NULL REFERENCES ppap_submissions(id),
            element TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'pending',
            reference TEXT NOT NULL DEFAULT '', notes TEXT NOT NULL DEFAULT '',
            actor TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE INDEX idx_ppap_elements_sub ON ppap_elements (submission_id, element);
        CREATE INDEX idx_ppap_part ON ppap_submissions (part_number, customer_code);
        """,
    ),
    (
        42,
        """
        CREATE TABLE customer_complaints (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            customer_code TEXT NOT NULL, part_number TEXT NOT NULL DEFAULT '',
            lot_code TEXT NOT NULL DEFAULT '', source TEXT NOT NULL,
            severity TEXT NOT NULL, title TEXT NOT NULL,
            description TEXT NOT NULL DEFAULT '', quantity INTEGER NOT NULL DEFAULT 0,
            received_on TEXT NOT NULL, response_due_on TEXT,
            status TEXT NOT NULL DEFAULT 'open', owner TEXT NOT NULL DEFAULT '',
            containment TEXT NOT NULL DEFAULT '', root_cause TEXT NOT NULL DEFAULT '',
            corrective_action TEXT NOT NULL DEFAULT '',
            verification TEXT NOT NULL DEFAULT '', closed_on TEXT,
            actor TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE INDEX idx_complaints_customer
            ON customer_complaints (customer_code, status);
        """,
    ),
    (
        43,
        """
        CREATE TABLE lpa_checks (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            layer TEXT NOT NULL, area TEXT NOT NULL, auditor TEXT NOT NULL,
            checked_on TEXT NOT NULL, actor TEXT NOT NULL,
            created_at TEXT NOT NULL);
        CREATE TABLE lpa_items (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            check_id INTEGER NOT NULL REFERENCES lpa_checks(id),
            question TEXT NOT NULL, result TEXT NOT NULL,
            correction TEXT NOT NULL DEFAULT '',
            actor TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE INDEX idx_lpa_items_check ON lpa_items (check_id, result);
        """,
    ),
    (
        44,
        """
        CREATE TABLE apqp_programmes (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            part_number TEXT NOT NULL, revision TEXT NOT NULL DEFAULT '',
            customer_code TEXT NOT NULL, title TEXT NOT NULL,
            phase TEXT NOT NULL DEFAULT 'planning',
            status TEXT NOT NULL DEFAULT 'active',
            owner TEXT NOT NULL DEFAULT '', sop_on TEXT,
            actor TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE TABLE apqp_deliverables (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            programme_id INTEGER NOT NULL REFERENCES apqp_programmes(id),
            phase TEXT NOT NULL, title TEXT NOT NULL,
            owner TEXT NOT NULL DEFAULT '', due_on TEXT,
            status TEXT NOT NULL DEFAULT 'pending',
            evidence TEXT NOT NULL DEFAULT '', completed_on TEXT,
            actor TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE TABLE apqp_gates (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            programme_id INTEGER NOT NULL REFERENCES apqp_programmes(id),
            phase TEXT NOT NULL, decision TEXT NOT NULL,
            reviewer TEXT NOT NULL, reviewed_on TEXT NOT NULL,
            conditions TEXT NOT NULL DEFAULT '',
            actor TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE TABLE apqp_milestones (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            programme_id INTEGER NOT NULL REFERENCES apqp_programmes(id),
            title TEXT NOT NULL, planned_on TEXT NOT NULL,
            forecast_on TEXT, actual_on TEXT,
            actor TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE TABLE launch_readiness_items (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            programme_id INTEGER NOT NULL REFERENCES apqp_programmes(id),
            area TEXT NOT NULL, title TEXT NOT NULL,
            owner TEXT NOT NULL DEFAULT '', due_on TEXT,
            status TEXT NOT NULL DEFAULT 'open',
            evidence TEXT NOT NULL DEFAULT '', closed_on TEXT,
            actor TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE INDEX idx_apqp_deliverables_prog
            ON apqp_deliverables (programme_id, phase, status);
        CREATE INDEX idx_apqp_gates_prog ON apqp_gates (programme_id, phase);
        CREATE INDEX idx_apqp_milestones_prog ON apqp_milestones (programme_id, planned_on);
        CREATE INDEX idx_readiness_prog ON launch_readiness_items (programme_id, status);
        """,
    ),
    (
        45,
        """
        CREATE TABLE quality_cost_entries (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            category TEXT NOT NULL, subcategory TEXT NOT NULL DEFAULT 'other',
            amount_cents INTEGER NOT NULL, incurred_on TEXT NOT NULL,
            customer_code TEXT NOT NULL DEFAULT '',
            part_number TEXT NOT NULL DEFAULT '',
            source_ref TEXT NOT NULL DEFAULT '', notes TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'recorded',
            void_reason TEXT NOT NULL DEFAULT '',
            actor TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE TABLE quality_cost_targets (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            period TEXT NOT NULL, category TEXT NOT NULL,
            target_cents INTEGER NOT NULL,
            actor TEXT NOT NULL, created_at TEXT NOT NULL,
            UNIQUE (period, category));
        CREATE INDEX idx_coq_entries_period
            ON quality_cost_entries (incurred_on, category, status);
        CREATE INDEX idx_coq_entries_customer
            ON quality_cost_entries (customer_code, incurred_on);
        """,
    ),
    (
        46,
        """
        CREATE TABLE energy_budgets (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            asset_kind TEXT NOT NULL, asset_code TEXT NOT NULL,
            period TEXT NOT NULL, budget_milli_kwh INTEGER NOT NULL,
            target_milli_kwh_per_tonne INTEGER,
            actor TEXT NOT NULL, created_at TEXT NOT NULL,
            UNIQUE (asset_kind, asset_code, period));
        CREATE TABLE energy_reviews (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            period TEXT NOT NULL, reviewer TEXT NOT NULL,
            reviewed_on TEXT NOT NULL, summary TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'open',
            actor TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE TABLE energy_review_actions (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            review_id INTEGER NOT NULL REFERENCES energy_reviews(id),
            title TEXT NOT NULL, owner TEXT NOT NULL DEFAULT '',
            due_on TEXT, status TEXT NOT NULL DEFAULT 'open',
            evidence TEXT NOT NULL DEFAULT '',
            saving_milli_kwh INTEGER,
            actor TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE INDEX idx_energy_budgets_period ON energy_budgets (period, asset_code);
        CREATE INDEX idx_energy_actions_review
            ON energy_review_actions (review_id, status);
        """,
    ),
    (
        47,
        """
        CREATE TABLE supplier_development_plans (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            supplier_id INTEGER NOT NULL REFERENCES suppliers(id),
            title TEXT NOT NULL, objective TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'draft',
            owner TEXT NOT NULL DEFAULT '', started_on TEXT, target_on TEXT,
            actor TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE TABLE supplier_visits (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            supplier_id INTEGER NOT NULL REFERENCES suppliers(id),
            visited_on TEXT NOT NULL, visitor TEXT NOT NULL,
            purpose TEXT NOT NULL, outcome TEXT NOT NULL,
            findings TEXT NOT NULL DEFAULT '', next_visit_on TEXT,
            actor TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE TABLE supplier_improvement_projects (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            supplier_id INTEGER NOT NULL REFERENCES suppliers(id),
            plan_id INTEGER REFERENCES supplier_development_plans(id),
            title TEXT NOT NULL, baseline TEXT NOT NULL DEFAULT '',
            target TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'open',
            owner TEXT NOT NULL DEFAULT '', due_on TEXT,
            result TEXT NOT NULL DEFAULT '', completed_on TEXT,
            actor TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE TABLE supplier_phase_outs (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            supplier_id INTEGER NOT NULL REFERENCES suppliers(id),
            reason TEXT NOT NULL, notice_on TEXT, last_order_on TEXT,
            replacement_supplier_code TEXT NOT NULL DEFAULT '',
            stock_cover_days INTEGER,
            status TEXT NOT NULL DEFAULT 'planned',
            notes TEXT NOT NULL DEFAULT '',
            actor TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE INDEX idx_dev_plans_supplier
            ON supplier_development_plans (supplier_id, status);
        CREATE INDEX idx_supplier_visits_supplier ON supplier_visits (supplier_id, visited_on);
        CREATE INDEX idx_improvement_supplier
            ON supplier_improvement_projects (supplier_id, status);
        CREATE INDEX idx_phase_out_supplier ON supplier_phase_outs (supplier_id, status);
        """,
    ),
    (
        48,
        """
        CREATE TABLE charge_profiles (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            part_number TEXT NOT NULL UNIQUE,
            charge_g_per_casting INTEGER NOT NULL,
            yield_bp INTEGER NOT NULL DEFAULT 10000,
            cores_per_casting INTEGER NOT NULL DEFAULT 0,
            actor TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE TABLE charge_profile_lines (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            profile_id INTEGER NOT NULL REFERENCES charge_profiles(id),
            material_kind TEXT NOT NULL, share_bp INTEGER NOT NULL,
            actor TEXT NOT NULL, created_at TEXT NOT NULL,
            UNIQUE (profile_id, material_kind));
        CREATE TABLE mrp_runs (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            horizon_days INTEGER NOT NULL, run_on TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'draft',
            notes TEXT NOT NULL DEFAULT '',
            actor TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE TABLE mrp_requirements (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            run_id INTEGER NOT NULL REFERENCES mrp_runs(id),
            kind TEXT NOT NULL, item_code TEXT NOT NULL,
            required_qty INTEGER NOT NULL, on_hand_qty INTEGER NOT NULL,
            shortage_qty INTEGER NOT NULL, suggested_qty INTEGER NOT NULL,
            need_by_on TEXT,
            actor TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE INDEX idx_mrp_requirements_run ON mrp_requirements (run_id, kind);
        CREATE INDEX idx_charge_lines_profile ON charge_profile_lines (profile_id);
        """,
    ),
    (
        49,
        """
        CREATE TABLE capacity_resources (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            resource_kind TEXT NOT NULL, asset_code TEXT NOT NULL DEFAULT '',
            hours_per_day INTEGER NOT NULL, days_per_week INTEGER NOT NULL,
            efficiency_bp INTEGER NOT NULL DEFAULT 10000,
            actor TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE TABLE part_routings (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            part_number TEXT NOT NULL, resource_kind TEXT NOT NULL,
            minutes_per_casting INTEGER NOT NULL,
            setup_minutes INTEGER NOT NULL DEFAULT 0,
            actor TEXT NOT NULL, created_at TEXT NOT NULL,
            UNIQUE (part_number, resource_kind));
        CREATE TABLE capacity_scenarios (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL, horizon_days INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'draft',
            actor TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE TABLE capacity_demands (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            scenario_id INTEGER NOT NULL REFERENCES capacity_scenarios(id),
            part_number TEXT NOT NULL, quantity INTEGER NOT NULL,
            due_on TEXT,
            actor TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE TABLE capacity_evaluations (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            scenario_id INTEGER NOT NULL REFERENCES capacity_scenarios(id),
            resource_kind TEXT NOT NULL,
            required_minutes INTEGER NOT NULL,
            available_minutes INTEGER NOT NULL,
            utilisation_bp INTEGER NOT NULL,
            evaluated_on TEXT NOT NULL,
            actor TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE INDEX idx_capacity_demands_scenario ON capacity_demands (scenario_id);
        CREATE INDEX idx_capacity_eval_scenario ON capacity_evaluations (scenario_id);
        CREATE INDEX idx_routings_part ON part_routings (part_number);
        """,
    ),
    (
        50,
        """
        CREATE TABLE customer_scorecards (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            customer_id INTEGER NOT NULL REFERENCES customers(id),
            period TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'draft',
            published_on TEXT,
            actor TEXT NOT NULL, created_at TEXT NOT NULL,
            UNIQUE (customer_id, period));
        CREATE TABLE scorecard_metrics (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            scorecard_id INTEGER NOT NULL REFERENCES customer_scorecards(id),
            metric_kind TEXT NOT NULL, score_bp INTEGER NOT NULL,
            weight_bp INTEGER NOT NULL, note TEXT NOT NULL DEFAULT '',
            actor TEXT NOT NULL, created_at TEXT NOT NULL,
            UNIQUE (scorecard_id, metric_kind));
        CREATE TABLE scorecard_actions (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            scorecard_id INTEGER NOT NULL REFERENCES customer_scorecards(id),
            description TEXT NOT NULL, owner TEXT NOT NULL DEFAULT '',
            due_on TEXT, status TEXT NOT NULL DEFAULT 'open',
            evidence TEXT NOT NULL DEFAULT '',
            actor TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE INDEX idx_scorecards_customer ON customer_scorecards (customer_id, period);
        CREATE INDEX idx_scorecard_metrics_card ON scorecard_metrics (scorecard_id);
        CREATE INDEX idx_scorecard_actions_card ON scorecard_actions (scorecard_id, status);
        """,
    ),
    (
        51,
        """
        CREATE TABLE warranty_claims (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            customer_id INTEGER NOT NULL REFERENCES customers(id),
            part_number TEXT NOT NULL, failure_mode TEXT NOT NULL,
            quantity_claimed INTEGER NOT NULL,
            quantity_confirmed INTEGER NOT NULL DEFAULT 0,
            claim_cost_cents INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'open',
            heat_code TEXT NOT NULL DEFAULT '',
            reported_on TEXT NOT NULL, closed_on TEXT,
            resolution TEXT NOT NULL DEFAULT '',
            actor TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE INDEX idx_warranty_customer ON warranty_claims (customer_id, status);
        CREATE INDEX idx_warranty_part ON warranty_claims (part_number, failure_mode);
        CREATE INDEX idx_warranty_reported ON warranty_claims (reported_on);
        """,
    ),
    (
        52,
        """
        CREATE TABLE containment_plans (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            customer_id INTEGER NOT NULL REFERENCES customers(id),
            part_number TEXT NOT NULL, reason TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'active',
            started_on TEXT NOT NULL, review_on TEXT,
            exit_quantity INTEGER NOT NULL,
            exit_defect_bp INTEGER NOT NULL DEFAULT 0,
            exited_on TEXT, extension_reason TEXT NOT NULL DEFAULT '',
            actor TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE TABLE containment_inspections (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            plan_id INTEGER NOT NULL REFERENCES containment_plans(id),
            inspected_on TEXT NOT NULL,
            quantity_inspected INTEGER NOT NULL,
            defects_found INTEGER NOT NULL DEFAULT 0,
            escapes INTEGER NOT NULL DEFAULT 0,
            inspector TEXT NOT NULL DEFAULT '',
            actor TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE INDEX idx_containment_customer ON containment_plans (customer_id, status);
        CREATE INDEX idx_containment_insp_plan ON containment_inspections (plan_id);
        """,
    ),
    (
        53,
        """
        CREATE TABLE shift_records (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            asset_code TEXT NOT NULL, shift_on TEXT NOT NULL,
            planned_minutes INTEGER NOT NULL,
            ideal_cycle_seconds INTEGER NOT NULL,
            total_count INTEGER NOT NULL DEFAULT 0,
            good_count INTEGER NOT NULL DEFAULT 0,
            actor TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE TABLE downtime_events (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            asset_code TEXT NOT NULL, category TEXT NOT NULL,
            reason TEXT NOT NULL, started_at TEXT NOT NULL,
            ended_at TEXT, minutes INTEGER NOT NULL DEFAULT 0,
            note TEXT NOT NULL DEFAULT '',
            actor TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE INDEX idx_shift_asset ON shift_records (asset_code, shift_on);
        CREATE INDEX idx_downtime_asset ON downtime_events (asset_code, started_at);
        """,
    ),
    (
        54,
        """
        CREATE TABLE lpa_schedules (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            layer TEXT NOT NULL, area TEXT NOT NULL,
            frequency_days INTEGER NOT NULL,
            auditor_role TEXT NOT NULL DEFAULT '',
            next_due_on TEXT NOT NULL,
            last_completed_on TEXT,
            active INTEGER NOT NULL DEFAULT 1,
            actor TEXT NOT NULL, created_at TEXT NOT NULL,
            UNIQUE (layer, area));
        CREATE TABLE lpa_questions (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            layer TEXT NOT NULL, area TEXT NOT NULL DEFAULT '',
            question TEXT NOT NULL,
            active INTEGER NOT NULL DEFAULT 1,
            actor TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE TABLE lpa_completions (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            schedule_id INTEGER NOT NULL REFERENCES lpa_schedules(id),
            check_code TEXT NOT NULL DEFAULT '',
            completed_on TEXT NOT NULL, due_on TEXT NOT NULL,
            on_time INTEGER NOT NULL DEFAULT 1,
            actor TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE INDEX idx_lpa_sched_due ON lpa_schedules (active, next_due_on);
        CREATE INDEX idx_lpa_questions_layer ON lpa_questions (layer, area, active);
        CREATE INDEX idx_lpa_completions_sched ON lpa_completions (schedule_id);
        """,
    ),
    (
        55,
        """
        CREATE TABLE ht_qualifications (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            asset_code TEXT NOT NULL, cycle_type TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'qualified',
            qualified_on TEXT NOT NULL, expires_on TEXT NOT NULL,
            setpoint_c INTEGER NOT NULL,
            tolerance_c INTEGER NOT NULL,
            actor TEXT NOT NULL, created_at TEXT NOT NULL,
            UNIQUE (asset_code, cycle_type));
        CREATE TABLE ht_surveys (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            qualification_id INTEGER NOT NULL REFERENCES ht_qualifications(id),
            survey_kind TEXT NOT NULL, surveyed_on TEXT NOT NULL,
            setpoint_c INTEGER NOT NULL,
            measured_min_c INTEGER NOT NULL,
            measured_max_c INTEGER NOT NULL,
            result TEXT NOT NULL,
            surveyor TEXT NOT NULL DEFAULT '',
            actor TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE INDEX idx_ht_qual_asset ON ht_qualifications (asset_code, status);
        CREATE INDEX idx_ht_surveys_qual ON ht_surveys (qualification_id, surveyed_on);
        """,
    ),
)

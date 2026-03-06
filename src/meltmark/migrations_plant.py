"""Append-only schema migrations for the plant-floor modules,
continuing the single sequence in migrations.py. Never edit a
shipped migration; add the next number here."""

_ID_CODE = "id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,"
_ACTOR = "actor TEXT NOT NULL, created_at TEXT NOT NULL"
_NOTES_COL = "notes TEXT NOT NULL DEFAULT '',"

PLANT_MIGRATIONS: tuple[tuple[int, str], ...] = (
    (
        103,
        f"""
        CREATE TABLE reclaimers (
            {_ID_CODE}
            name TEXT NOT NULL,
            kind TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'standby',
            capacity_kg_per_hour INTEGER NOT NULL,
            recovery_min_bp INTEGER NOT NULL DEFAULT 8000,
            loi_max_bp INTEGER NOT NULL DEFAULT 100,
            {_NOTES_COL}
            {_ACTOR});
        CREATE TABLE reclaim_batches (
            {_ID_CODE}
            reclaimer_id INTEGER NOT NULL REFERENCES reclaimers(id),
            run_on TEXT NOT NULL,
            input_kg INTEGER NOT NULL,
            output_kg INTEGER NOT NULL,
            loi_bp INTEGER NOT NULL DEFAULT 0,
            verdict TEXT NOT NULL,
            {_ACTOR});
        CREATE TABLE reclaim_energy (
            {_ID_CODE}
            reclaimer_id INTEGER NOT NULL REFERENCES reclaimers(id),
            used_on TEXT NOT NULL,
            kwh_milli INTEGER NOT NULL,
            cost_cents INTEGER NOT NULL DEFAULT 0,
            {_NOTES_COL}
            {_ACTOR});
        CREATE INDEX idx_reclaimers_status
            ON reclaimers (status, kind);
        CREATE INDEX idx_reclaim_batches_reclaimer
            ON reclaim_batches (reclaimer_id, run_on);
        CREATE INDEX idx_reclaim_energy_reclaimer
            ON reclaim_energy (reclaimer_id, used_on);
        """,
    ),
    (
        104,
        f"""
        CREATE TABLE core_stores (
            {_ID_CODE}
            name TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'open',
            humidity_max_bp INTEGER NOT NULL DEFAULT 6000,
            shelf_life_days INTEGER NOT NULL DEFAULT 14,
            {_NOTES_COL}
            {_ACTOR});
        CREATE TABLE core_batches (
            {_ID_CODE}
            store_id INTEGER NOT NULL REFERENCES core_stores(id),
            part_number TEXT NOT NULL,
            quantity INTEGER NOT NULL,
            stored_on TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'stored',
            {_ACTOR});
        CREATE TABLE core_store_readings (
            {_ID_CODE}
            store_id INTEGER NOT NULL REFERENCES core_stores(id),
            read_on TEXT NOT NULL,
            humidity_bp INTEGER NOT NULL,
            temperature_c INTEGER NOT NULL DEFAULT 0,
            verdict TEXT NOT NULL,
            {_ACTOR});
        CREATE INDEX idx_core_stores_status
            ON core_stores (status);
        CREATE INDEX idx_core_batches_store
            ON core_batches (store_id, stored_on);
        CREATE INDEX idx_core_store_readings_store
            ON core_store_readings (store_id, read_on);
        """,
    ),
    (
        105,
        f"""
        CREATE TABLE fettling_cells (
            {_ID_CODE}
            name TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'standby',
            wheel_kind TEXT NOT NULL,
            wheel_diameter_min_mm INTEGER NOT NULL,
            extraction_min_milli_ms INTEGER NOT NULL DEFAULT 500,
            {_NOTES_COL}
            {_ACTOR});
        CREATE TABLE wheel_checks (
            {_ID_CODE}
            cell_id INTEGER NOT NULL REFERENCES fettling_cells(id),
            checked_on TEXT NOT NULL,
            wheel_diameter_mm INTEGER NOT NULL,
            extraction_milli_ms INTEGER NOT NULL DEFAULT 0,
            result TEXT NOT NULL,
            {_ACTOR});
        CREATE TABLE fettling_shifts (
            {_ID_CODE}
            cell_id INTEGER NOT NULL REFERENCES fettling_cells(id),
            part_number TEXT NOT NULL,
            quantity INTEGER NOT NULL,
            minutes INTEGER NOT NULL,
            worked_on TEXT NOT NULL,
            {_ACTOR});
        CREATE INDEX idx_fettling_cells_status
            ON fettling_cells (status, wheel_kind);
        CREATE INDEX idx_wheel_checks_cell
            ON wheel_checks (cell_id, checked_on);
        CREATE INDEX idx_fettling_shifts_cell
            ON fettling_shifts (cell_id, worked_on);
        """,
    ),
    (
        106,
        f"""
        CREATE TABLE shakeout_lines (
            {_ID_CODE}
            name TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'standby',
            temp_max_c INTEGER NOT NULL,
            cooling_min_minutes INTEGER NOT NULL DEFAULT 0,
            {_NOTES_COL}
            {_ACTOR});
        CREATE TABLE shakeout_runs (
            {_ID_CODE}
            line_id INTEGER NOT NULL REFERENCES shakeout_lines(id),
            part_number TEXT NOT NULL,
            quantity INTEGER NOT NULL,
            run_on TEXT NOT NULL,
            temp_c INTEGER NOT NULL,
            cooling_minutes INTEGER NOT NULL DEFAULT 0,
            verdict TEXT NOT NULL,
            {_ACTOR});
        CREATE TABLE sand_returns (
            {_ID_CODE}
            line_id INTEGER NOT NULL REFERENCES shakeout_lines(id),
            returned_on TEXT NOT NULL,
            kg INTEGER NOT NULL,
            {_NOTES_COL}
            {_ACTOR});
        CREATE INDEX idx_shakeout_lines_status
            ON shakeout_lines (status);
        CREATE INDEX idx_shakeout_runs_line
            ON shakeout_runs (line_id, run_on);
        CREATE INDEX idx_sand_returns_line
            ON sand_returns (line_id, returned_on);
        """,
    ),
    (
        107,
        f"""
        CREATE TABLE dispatch_bays (
            {_ID_CODE}
            name TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'open',
            weight_limit_kg INTEGER NOT NULL,
            {_NOTES_COL}
            {_ACTOR});
        CREATE TABLE loadings (
            {_ID_CODE}
            bay_id INTEGER NOT NULL REFERENCES dispatch_bays(id),
            vehicle_ref TEXT NOT NULL,
            loaded_on TEXT NOT NULL,
            weight_kg INTEGER NOT NULL,
            quantity INTEGER NOT NULL DEFAULT 0,
            restraint TEXT NOT NULL,
            verdict TEXT NOT NULL,
            {_ACTOR});
        CREATE TABLE bay_checks (
            {_ID_CODE}
            bay_id INTEGER NOT NULL REFERENCES dispatch_bays(id),
            checked_on TEXT NOT NULL,
            result TEXT NOT NULL,
            {_NOTES_COL}
            {_ACTOR});
        CREATE INDEX idx_dispatch_bays_status
            ON dispatch_bays (status);
        CREATE INDEX idx_loadings_bay
            ON loadings (bay_id, loaded_on);
        CREATE INDEX idx_bay_checks_bay
            ON bay_checks (bay_id, checked_on);
        """,
    ),
    (
        108,
        f"""
        CREATE TABLE pattern_racks (
            {_ID_CODE}
            name TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'open',
            capacity INTEGER NOT NULL,
            {_NOTES_COL}
            {_ACTOR});
        CREATE TABLE pattern_inspections (
            {_ID_CODE}
            rack_id INTEGER NOT NULL REFERENCES pattern_racks(id),
            pattern_code TEXT NOT NULL,
            inspected_on TEXT NOT NULL,
            condition TEXT NOT NULL,
            {_NOTES_COL}
            {_ACTOR});
        CREATE TABLE pattern_repairs (
            {_ID_CODE}
            rack_id INTEGER NOT NULL REFERENCES pattern_racks(id),
            pattern_code TEXT NOT NULL,
            opened_on TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'open',
            cost_cents INTEGER NOT NULL DEFAULT 0,
            {_NOTES_COL}
            {_ACTOR});
        CREATE TABLE pattern_loans (
            {_ID_CODE}
            rack_id INTEGER NOT NULL REFERENCES pattern_racks(id),
            pattern_code TEXT NOT NULL,
            borrower TEXT NOT NULL,
            loaned_on TEXT NOT NULL,
            due_on TEXT NOT NULL,
            returned_on TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'out',
            {_ACTOR});
        CREATE INDEX idx_pattern_racks_status
            ON pattern_racks (status);
        CREATE INDEX idx_pattern_inspections_rack
            ON pattern_inspections (rack_id, inspected_on);
        CREATE INDEX idx_pattern_repairs_rack
            ON pattern_repairs (rack_id, opened_on);
        CREATE INDEX idx_pattern_loans_rack
            ON pattern_loans (rack_id, due_on);
        """,
    ),
    (
        109,
        f"""
        CREATE TABLE simulation_runs (
            {_ID_CODE}
            part_number TEXT NOT NULL,
            alloy_code TEXT NOT NULL,
            software TEXT NOT NULL DEFAULT '',
            mesh_elements INTEGER NOT NULL DEFAULT 0,
            pouring_temp_c INTEGER NOT NULL,
            mould_temp_c INTEGER NOT NULL,
            predicted_shrinkage_bp INTEGER NOT NULL,
            predicted_porosity_bp INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'draft',
            run_on TEXT NOT NULL,
            {_NOTES_COL}
            {_ACTOR});
        CREATE TABLE simulation_findings (
            {_ID_CODE}
            run_id INTEGER NOT NULL REFERENCES simulation_runs(id),
            kind TEXT NOT NULL,
            location TEXT NOT NULL DEFAULT '',
            severity_bp INTEGER NOT NULL,
            disposition TEXT NOT NULL DEFAULT 'open',
            {_NOTES_COL}
            {_ACTOR});
        CREATE TABLE simulation_actuals (
            {_ID_CODE}
            run_id INTEGER NOT NULL REFERENCES simulation_runs(id),
            lot_code TEXT NOT NULL DEFAULT '',
            quantity INTEGER NOT NULL,
            scrap_quantity INTEGER NOT NULL DEFAULT 0,
            actual_porosity_bp INTEGER NOT NULL,
            porosity_error_bp INTEGER NOT NULL,
            verdict TEXT NOT NULL,
            compared_on TEXT NOT NULL,
            {_ACTOR});
        CREATE INDEX idx_simulation_runs_part
            ON simulation_runs (part_number, status);
        CREATE INDEX idx_simulation_findings_run
            ON simulation_findings (run_id, disposition);
        CREATE INDEX idx_simulation_actuals_run
            ON simulation_actuals (run_id, verdict);
        """,
    ),
    (
        110,
        f"""
        CREATE TABLE lev_hoods (
            {_ID_CODE}
            name TEXT NOT NULL,
            area TEXT NOT NULL DEFAULT '',
            kind TEXT NOT NULL,
            design_velocity_milli_ms INTEGER NOT NULL,
            duct_diameter_mm INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'standby',
            {_NOTES_COL}
            {_ACTOR});
        CREATE TABLE lev_readings (
            {_ID_CODE}
            hood_id INTEGER NOT NULL REFERENCES lev_hoods(id),
            read_on TEXT NOT NULL,
            face_velocity_milli_ms INTEGER NOT NULL,
            duct_pressure_pa INTEGER NOT NULL DEFAULT 0,
            verdict TEXT NOT NULL,
            {_NOTES_COL}
            {_ACTOR});
        CREATE TABLE lev_filter_changes (
            {_ID_CODE}
            hood_id INTEGER NOT NULL REFERENCES lev_hoods(id),
            kind TEXT NOT NULL,
            changed_on TEXT NOT NULL,
            pressure_drop_pa INTEGER NOT NULL DEFAULT 0,
            cost_cents INTEGER NOT NULL DEFAULT 0,
            {_NOTES_COL}
            {_ACTOR});
        CREATE INDEX idx_lev_hoods_status
            ON lev_hoods (status, area);
        CREATE INDEX idx_lev_readings_hood
            ON lev_readings (hood_id, read_on);
        CREATE INDEX idx_lev_filter_changes_hood
            ON lev_filter_changes (hood_id, changed_on);
        """,
    ),
    (
        111,
        f"""
        CREATE TABLE lube_points (
            {_ID_CODE}
            name TEXT NOT NULL,
            asset_code TEXT NOT NULL DEFAULT '',
            lubricant TEXT NOT NULL,
            kind TEXT NOT NULL,
            interval_days INTEGER NOT NULL,
            dose_ml INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'active',
            {_NOTES_COL}
            {_ACTOR});
        CREATE TABLE lube_completions (
            {_ID_CODE}
            point_id INTEGER NOT NULL REFERENCES lube_points(id),
            done_on TEXT NOT NULL,
            quantity_ml INTEGER NOT NULL DEFAULT 0,
            condition TEXT NOT NULL DEFAULT 'ok',
            {_NOTES_COL}
            {_ACTOR});
        CREATE INDEX idx_lube_points_status
            ON lube_points (status, asset_code);
        CREATE INDEX idx_lube_completions_point
            ON lube_completions (point_id, done_on);
        """,
    ),
    (
        112,
        f"""
        CREATE TABLE gas_tanks (
            {_ID_CODE}
            name TEXT NOT NULL,
            gas TEXT NOT NULL,
            capacity_litres INTEGER NOT NULL,
            reorder_litres INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'in_service',
            {_NOTES_COL}
            {_ACTOR});
        CREATE TABLE gas_events (
            {_ID_CODE}
            tank_id INTEGER NOT NULL REFERENCES gas_tanks(id),
            kind TEXT NOT NULL,
            litres INTEGER NOT NULL,
            event_on TEXT NOT NULL,
            cost_cents INTEGER NOT NULL DEFAULT 0,
            {_NOTES_COL}
            {_ACTOR});
        CREATE INDEX idx_gas_tanks_gas
            ON gas_tanks (gas, status);
        CREATE INDEX idx_gas_events_tank
            ON gas_events (tank_id, event_on);
        """,
    ),
    (
        113,
        f"""
        CREATE TABLE degassers (
            {_ID_CODE}
            name TEXT NOT NULL,
            kind TEXT NOT NULL,
            rotor_rpm INTEGER NOT NULL DEFAULT 0,
            hydrogen_limit_milli INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'available',
            {_NOTES_COL}
            {_ACTOR});
        CREATE TABLE degas_treatments (
            {_ID_CODE}
            degasser_id INTEGER NOT NULL REFERENCES degassers(id),
            heat_code TEXT NOT NULL DEFAULT '',
            alloy_code TEXT NOT NULL DEFAULT '',
            minutes INTEGER NOT NULL,
            hydrogen_before_milli INTEGER NOT NULL,
            hydrogen_after_milli INTEGER NOT NULL,
            verdict TEXT NOT NULL,
            treated_on TEXT NOT NULL,
            {_NOTES_COL}
            {_ACTOR});
        CREATE INDEX idx_degassers_status
            ON degassers (status, kind);
        CREATE INDEX idx_degas_treatments_unit
            ON degas_treatments (degasser_id, treated_on);
        """,
    ),
    (
        114,
        f"""
        CREATE TABLE shell_builds (
            {_ID_CODE}
            part_number TEXT NOT NULL,
            pattern_code TEXT NOT NULL DEFAULT '',
            target_layers INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'building',
            started_on TEXT NOT NULL,
            {_NOTES_COL}
            {_ACTOR});
        CREATE TABLE shell_layers (
            {_ID_CODE}
            build_id INTEGER NOT NULL REFERENCES shell_builds(id),
            layer_no INTEGER NOT NULL,
            kind TEXT NOT NULL,
            slurry TEXT NOT NULL DEFAULT '',
            stucco TEXT NOT NULL DEFAULT '',
            dried_minutes INTEGER NOT NULL DEFAULT 0,
            applied_on TEXT NOT NULL,
            {_NOTES_COL}
            {_ACTOR});
        CREATE INDEX idx_shell_builds_status
            ON shell_builds (status, part_number);
        CREATE INDEX idx_shell_layers_build
            ON shell_layers (build_id, layer_no);
        """,
    ),
    (
        115,
        f"""
        CREATE TABLE surcharge_indexes (
            {_ID_CODE}
            name TEXT NOT NULL,
            metal TEXT NOT NULL,
            base_cents_per_kg INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'active',
            {_NOTES_COL}
            {_ACTOR});
        CREATE TABLE surcharge_points (
            {_ID_CODE}
            index_id INTEGER NOT NULL REFERENCES surcharge_indexes(id),
            period TEXT NOT NULL,
            value_cents_per_kg INTEGER NOT NULL,
            {_NOTES_COL}
            {_ACTOR});
        CREATE INDEX idx_surcharge_indexes_metal
            ON surcharge_indexes (metal, status);
        CREATE INDEX idx_surcharge_points_index
            ON surcharge_points (index_id, period);
        """,
    ),
    (
        116,
        f"""
        CREATE TABLE consignment_accounts (
            {_ID_CODE}
            customer_code TEXT NOT NULL,
            part_number TEXT NOT NULL,
            site TEXT NOT NULL DEFAULT '',
            unit_price_cents INTEGER NOT NULL DEFAULT 0,
            min_quantity INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'active',
            {_NOTES_COL}
            {_ACTOR});
        CREATE TABLE consignment_events (
            {_ID_CODE}
            account_id INTEGER NOT NULL REFERENCES consignment_accounts(id),
            kind TEXT NOT NULL,
            quantity INTEGER NOT NULL,
            event_on TEXT NOT NULL,
            reference TEXT NOT NULL DEFAULT '',
            {_NOTES_COL}
            {_ACTOR});
        CREATE INDEX idx_consignment_accounts_customer
            ON consignment_accounts (customer_code, status);
        CREATE INDEX idx_consignment_events_account
            ON consignment_events (account_id, event_on);
        """,
    ),
    (
        117,
        f"""
        CREATE TABLE carriers (
            {_ID_CODE}
            name TEXT NOT NULL,
            kind TEXT NOT NULL DEFAULT 'road',
            payment_terms_days INTEGER NOT NULL DEFAULT 30,
            insurance_limit_cents INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'active',
            {_NOTES_COL}
            {_ACTOR});
        CREATE TABLE freight_bookings (
            {_ID_CODE}
            carrier_id INTEGER NOT NULL REFERENCES carriers(id),
            origin TEXT NOT NULL,
            destination TEXT NOT NULL,
            weight_kg INTEGER NOT NULL,
            quoted_cents INTEGER NOT NULL,
            invoiced_cents INTEGER,
            status TEXT NOT NULL DEFAULT 'booked',
            booked_on TEXT NOT NULL,
            promised_on TEXT,
            delivered_on TEXT,
            {_NOTES_COL}
            {_ACTOR});
        CREATE TABLE freight_claims (
            {_ID_CODE}
            booking_id INTEGER NOT NULL REFERENCES freight_bookings(id),
            kind TEXT NOT NULL,
            claimed_cents INTEGER NOT NULL,
            recovered_cents INTEGER,
            status TEXT NOT NULL DEFAULT 'open',
            opened_on TEXT NOT NULL,
            settled_on TEXT,
            {_NOTES_COL}
            {_ACTOR});
        CREATE INDEX idx_carriers_status ON carriers (status, kind);
        CREATE INDEX idx_freight_bookings_carrier
            ON freight_bookings (carrier_id, status);
        CREATE INDEX idx_freight_claims_booking
            ON freight_claims (booking_id, status);
        """,
    ),
    (
        118,
        f"""
        CREATE TABLE core_shooters (
            {_ID_CODE}
            name TEXT NOT NULL,
            kind TEXT NOT NULL DEFAULT 'cold_box',
            amine_limit_milli_ppm INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'available',
            {_NOTES_COL}
            {_ACTOR});
        CREATE TABLE shooter_shots (
            {_ID_CODE}
            shooter_id INTEGER NOT NULL REFERENCES core_shooters(id),
            core_box TEXT NOT NULL,
            part_number TEXT NOT NULL DEFAULT '',
            sand_kg INTEGER NOT NULL,
            amine_ml INTEGER NOT NULL DEFAULT 0,
            cure_seconds INTEGER NOT NULL DEFAULT 0,
            good_cores INTEGER NOT NULL,
            scrap_cores INTEGER NOT NULL DEFAULT 0,
            shot_on TEXT NOT NULL,
            {_NOTES_COL}
            {_ACTOR});
        CREATE TABLE scrubber_readings (
            {_ID_CODE}
            shooter_id INTEGER NOT NULL REFERENCES core_shooters(id),
            read_on TEXT NOT NULL,
            amine_milli_ppm INTEGER NOT NULL,
            verdict TEXT NOT NULL,
            {_NOTES_COL}
            {_ACTOR});
        CREATE INDEX idx_core_shooters_status
            ON core_shooters (status, kind);
        CREATE INDEX idx_shooter_shots_shooter
            ON shooter_shots (shooter_id, shot_on);
        CREATE INDEX idx_scrubber_readings_shooter
            ON scrubber_readings (shooter_id, read_on);
        """,
    ),
    (
        119,
        f"""
        CREATE TABLE surveillance_programmes (
            {_ID_CODE}
            name TEXT NOT NULL,
            kind TEXT NOT NULL,
            interval_days INTEGER NOT NULL DEFAULT 365,
            status TEXT NOT NULL DEFAULT 'active',
            {_NOTES_COL}
            {_ACTOR});
        CREATE TABLE surveillance_enrolments (
            {_ID_CODE}
            programme_id INTEGER NOT NULL
                REFERENCES surveillance_programmes(id),
            employee_code TEXT NOT NULL,
            enrolled_on TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'active',
            {_NOTES_COL}
            {_ACTOR});
        CREATE TABLE surveillance_tests (
            {_ID_CODE}
            enrolment_id INTEGER NOT NULL
                REFERENCES surveillance_enrolments(id),
            tested_on TEXT NOT NULL,
            result TEXT NOT NULL,
            next_due_on TEXT,
            {_NOTES_COL}
            {_ACTOR});
        CREATE TABLE surveillance_referrals (
            {_ID_CODE}
            test_id INTEGER NOT NULL REFERENCES surveillance_tests(id),
            opened_on TEXT NOT NULL,
            due_on TEXT,
            status TEXT NOT NULL DEFAULT 'open',
            closed_on TEXT,
            {_NOTES_COL}
            {_ACTOR});
        CREATE INDEX idx_surveillance_programmes_kind
            ON surveillance_programmes (kind, status);
        CREATE INDEX idx_surveillance_enrolments_programme
            ON surveillance_enrolments (programme_id, status);
        CREATE INDEX idx_surveillance_tests_enrolment
            ON surveillance_tests (enrolment_id, tested_on);
        CREATE INDEX idx_surveillance_referrals_status
            ON surveillance_referrals (status, due_on);
        """,
    ),
    (
        120,
        f"""
        CREATE TABLE crib_items (
            {_ID_CODE}
            name TEXT NOT NULL,
            kind TEXT NOT NULL DEFAULT 'hand_tool',
            location TEXT NOT NULL DEFAULT '',
            replacement_cents INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'available',
            {_NOTES_COL}
            {_ACTOR});
        CREATE TABLE crib_issues (
            {_ID_CODE}
            item_id INTEGER NOT NULL REFERENCES crib_items(id),
            issued_to TEXT NOT NULL,
            job_ref TEXT NOT NULL DEFAULT '',
            issued_on TEXT NOT NULL,
            due_on TEXT,
            returned_on TEXT,
            condition TEXT,
            {_NOTES_COL}
            {_ACTOR});
        CREATE INDEX idx_crib_items_status ON crib_items (status, kind);
        CREATE INDEX idx_crib_issues_item
            ON crib_issues (item_id, issued_on);
        CREATE INDEX idx_crib_issues_due
            ON crib_issues (due_on, returned_on);
        """,
    ),
    (
        121,
        f"""
        CREATE TABLE wax_injectors (
            {_ID_CODE}
            name TEXT NOT NULL,
            temp_min_c INTEGER NOT NULL DEFAULT 0,
            temp_max_c INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'available',
            {_NOTES_COL}
            {_ACTOR});
        CREATE TABLE wax_batches (
            {_ID_CODE}
            kind TEXT NOT NULL DEFAULT 'virgin',
            kg INTEGER NOT NULL,
            ash_bp INTEGER NOT NULL DEFAULT 0,
            received_on TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'available',
            {_NOTES_COL}
            {_ACTOR});
        CREATE TABLE wax_injections (
            {_ID_CODE}
            injector_id INTEGER NOT NULL REFERENCES wax_injectors(id),
            batch_id INTEGER NOT NULL REFERENCES wax_batches(id),
            part_number TEXT NOT NULL DEFAULT '',
            temp_c INTEGER NOT NULL,
            good_patterns INTEGER NOT NULL,
            scrap_patterns INTEGER NOT NULL DEFAULT 0,
            wax_kg INTEGER NOT NULL DEFAULT 0,
            injected_on TEXT NOT NULL,
            {_NOTES_COL}
            {_ACTOR});
        CREATE INDEX idx_wax_injectors_status
            ON wax_injectors (status);
        CREATE INDEX idx_wax_batches_status
            ON wax_batches (status, kind);
        CREATE INDEX idx_wax_injections_injector
            ON wax_injections (injector_id, injected_on);
        """,
    ),
    (
        122,
        f"""
        CREATE TABLE die_cells (
            {_ID_CODE}
            name TEXT NOT NULL,
            clamp_tonnes INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'available',
            {_NOTES_COL}
            {_ACTOR});
        CREATE TABLE casting_dies (
            {_ID_CODE}
            part_number TEXT NOT NULL DEFAULT '',
            cavities INTEGER NOT NULL DEFAULT 1,
            service_interval_shots INTEGER NOT NULL DEFAULT 0,
            shots_since_service INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'available',
            {_NOTES_COL}
            {_ACTOR});
        CREATE TABLE die_casting_runs (
            {_ID_CODE}
            cell_id INTEGER NOT NULL REFERENCES die_cells(id),
            die_id INTEGER NOT NULL REFERENCES casting_dies(id),
            alloy_code TEXT NOT NULL DEFAULT '',
            shots INTEGER NOT NULL,
            good_castings INTEGER NOT NULL,
            scrap_castings INTEGER NOT NULL DEFAULT 0,
            cycle_seconds INTEGER NOT NULL DEFAULT 0,
            die_temp_c INTEGER NOT NULL DEFAULT 0,
            run_on TEXT NOT NULL,
            {_NOTES_COL}
            {_ACTOR});
        CREATE INDEX idx_die_cells_status ON die_cells (status);
        CREATE INDEX idx_casting_dies_status
            ON casting_dies (status);
        CREATE INDEX idx_die_casting_runs_cell
            ON die_casting_runs (cell_id, run_on);
        CREATE INDEX idx_die_casting_runs_die
            ON die_casting_runs (die_id, run_on);
        """,
    ),
    (
        123,
        """
        CREATE TABLE grind_wheels (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            kind TEXT NOT NULL,
            diameter_mm INTEGER NOT NULL DEFAULT 0,
            discard_mm INTEGER NOT NULL DEFAULT 0,
            max_rpm INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'in_stock',
            notes TEXT NOT NULL DEFAULT '',
            actor TEXT,
            created_at TEXT NOT NULL
        );
        CREATE TABLE grind_events (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            wheel_id INTEGER NOT NULL REFERENCES grind_wheels (id),
            event_kind TEXT NOT NULL,
            diameter_mm INTEGER NOT NULL DEFAULT 0,
            verdict TEXT NOT NULL DEFAULT '',
            machine_code TEXT NOT NULL DEFAULT '',
            event_on TEXT NOT NULL,
            notes TEXT NOT NULL DEFAULT '',
            actor TEXT,
            created_at TEXT NOT NULL
        );
        CREATE INDEX idx_grind_wheels_status
            ON grind_wheels (status);
        CREATE INDEX idx_grind_events_wheel
            ON grind_events (wheel_id, event_on);
        """,
    ),
    (
        124,
        """
        CREATE TABLE returnable_types (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            kind TEXT NOT NULL,
            deposit_cents INTEGER NOT NULL DEFAULT 0,
            owned INTEGER NOT NULL DEFAULT 0,
            notes TEXT NOT NULL DEFAULT '',
            actor TEXT,
            created_at TEXT NOT NULL
        );
        CREATE TABLE returnable_movements (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            type_id INTEGER NOT NULL REFERENCES returnable_types (id),
            movement TEXT NOT NULL,
            quantity INTEGER NOT NULL,
            customer_code TEXT NOT NULL DEFAULT '',
            moved_on TEXT NOT NULL,
            notes TEXT NOT NULL DEFAULT '',
            actor TEXT,
            created_at TEXT NOT NULL
        );
        CREATE INDEX idx_returnable_movements_type
            ON returnable_movements (type_id, moved_on);
        """,
    ),
    (
        125,
        """
        CREATE TABLE site_passes (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            kind TEXT NOT NULL,
            person_name TEXT NOT NULL,
            company TEXT NOT NULL DEFAULT '',
            host_code TEXT NOT NULL DEFAULT '',
            induction_on TEXT,
            expires_on TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'issued',
            notes TEXT NOT NULL DEFAULT '',
            actor TEXT,
            created_at TEXT NOT NULL
        );
        CREATE TABLE pass_events (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            pass_id INTEGER NOT NULL REFERENCES site_passes (id),
            event_kind TEXT NOT NULL,
            event_on TEXT NOT NULL,
            notes TEXT NOT NULL DEFAULT '',
            actor TEXT,
            created_at TEXT NOT NULL
        );
        CREATE INDEX idx_site_passes_status
            ON site_passes (status, expires_on);
        CREATE INDEX idx_pass_events_pass
            ON pass_events (pass_id, event_on);
        """,
    ),
    (
        126,
        """
        CREATE TABLE climate_zones (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL,
            humidity_min_bp INTEGER NOT NULL DEFAULT 4000,
            humidity_max_bp INTEGER NOT NULL DEFAULT 6000,
            temp_min_c INTEGER NOT NULL DEFAULT 10,
            temp_max_c INTEGER NOT NULL DEFAULT 25,
            reading_interval_days INTEGER NOT NULL DEFAULT 7,
            notes TEXT NOT NULL DEFAULT '',
            actor TEXT,
            created_at TEXT NOT NULL
        );
        CREATE TABLE climate_readings (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            zone_id INTEGER NOT NULL REFERENCES climate_zones (id),
            humidity_bp INTEGER NOT NULL,
            temp_c INTEGER NOT NULL,
            verdict TEXT NOT NULL,
            read_on TEXT NOT NULL,
            notes TEXT NOT NULL DEFAULT '',
            actor TEXT,
            created_at TEXT NOT NULL
        );
        CREATE INDEX idx_climate_readings_zone
            ON climate_readings (zone_id, read_on);
        """,
    ),
    (
        127,
        """
        CREATE TABLE brick_batches (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            kind TEXT NOT NULL,
            shape TEXT NOT NULL DEFAULT '',
            quantity INTEGER NOT NULL DEFAULT 0,
            reorder_level INTEGER NOT NULL DEFAULT 0,
            received_on TEXT NOT NULL,
            dried_on TEXT,
            notes TEXT NOT NULL DEFAULT '',
            actor TEXT,
            created_at TEXT NOT NULL
        );
        CREATE TABLE brick_issues (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            batch_id INTEGER NOT NULL REFERENCES brick_batches (id),
            quantity INTEGER NOT NULL,
            job_code TEXT NOT NULL DEFAULT '',
            issued_on TEXT NOT NULL,
            notes TEXT NOT NULL DEFAULT '',
            actor TEXT,
            created_at TEXT NOT NULL
        );
        CREATE INDEX idx_brick_issues_batch
            ON brick_issues (batch_id, issued_on);
        """,
    ),
    (
        128,
        """
        CREATE TABLE paint_booths (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL,
            design_velocity_milli INTEGER NOT NULL DEFAULT 500,
            max_pressure_pa INTEGER NOT NULL DEFAULT 250,
            status TEXT NOT NULL DEFAULT 'running',
            notes TEXT NOT NULL DEFAULT '',
            actor TEXT,
            created_at TEXT NOT NULL
        );
        CREATE TABLE booth_readings (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            booth_id INTEGER NOT NULL REFERENCES paint_booths (id),
            velocity_milli INTEGER NOT NULL,
            pressure_pa INTEGER NOT NULL,
            verdict TEXT NOT NULL,
            read_on TEXT NOT NULL,
            notes TEXT NOT NULL DEFAULT '',
            actor TEXT,
            created_at TEXT NOT NULL
        );
        CREATE TABLE booth_filter_changes (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            booth_id INTEGER NOT NULL REFERENCES paint_booths (id),
            filter_kind TEXT NOT NULL DEFAULT '',
            cost_cents INTEGER NOT NULL DEFAULT 0,
            changed_on TEXT NOT NULL,
            notes TEXT NOT NULL DEFAULT '',
            actor TEXT,
            created_at TEXT NOT NULL
        );
        CREATE INDEX idx_booth_readings_booth
            ON booth_readings (booth_id, read_on);
        CREATE INDEX idx_booth_filters_booth
            ON booth_filter_changes (booth_id, changed_on);
        """,
    ),
    (
        129,
        """
        CREATE TABLE import_runs (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            bundle_sha256 TEXT NOT NULL,
            bundle_version INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'complete',
            imported_rows INTEGER NOT NULL DEFAULT 0,
            error_rows INTEGER NOT NULL DEFAULT 0,
            section_count INTEGER NOT NULL DEFAULT 0,
            actor TEXT,
            created_at TEXT NOT NULL
        );
        CREATE INDEX idx_import_runs_hash
            ON import_runs (bundle_sha256, status);
        CREATE INDEX idx_import_runs_created
            ON import_runs (created_at, code);
        """,
    ),
    (
        130,
        """
        CREATE TABLE extinguishers (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            location TEXT NOT NULL,
            kind TEXT NOT NULL,
            nominal_weight_g INTEGER NOT NULL,
            manufactured_on TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'in_service',
            notes TEXT NOT NULL DEFAULT '',
            actor TEXT,
            created_at TEXT NOT NULL
        );
        CREATE TABLE extinguisher_checks (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            extinguisher_id INTEGER NOT NULL REFERENCES extinguishers (id),
            weight_g INTEGER NOT NULL,
            pressure_ok INTEGER NOT NULL,
            pin_sealed INTEGER NOT NULL,
            verdict TEXT NOT NULL,
            checked_on TEXT NOT NULL,
            notes TEXT NOT NULL DEFAULT '',
            actor TEXT,
            created_at TEXT NOT NULL
        );
        CREATE TABLE extinguisher_services (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            extinguisher_id INTEGER NOT NULL REFERENCES extinguishers (id),
            service_kind TEXT NOT NULL,
            cost_cents INTEGER NOT NULL DEFAULT 0,
            serviced_on TEXT NOT NULL,
            notes TEXT NOT NULL DEFAULT '',
            actor TEXT,
            created_at TEXT NOT NULL
        );
        CREATE INDEX idx_extinguisher_checks_unit
            ON extinguisher_checks (extinguisher_id, checked_on);
        CREATE INDEX idx_extinguisher_services_unit
            ON extinguisher_services (extinguisher_id, serviced_on);
        """,
    ),
    (
        131,
        """
        CREATE TABLE steam_traps (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            location TEXT NOT NULL,
            kind TEXT NOT NULL,
            orifice_mm INTEGER NOT NULL,
            pressure_kpa INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'in_service',
            notes TEXT NOT NULL DEFAULT '',
            actor TEXT,
            created_at TEXT NOT NULL
        );
        CREATE TABLE trap_surveys (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            trap_id INTEGER NOT NULL REFERENCES steam_traps (id),
            condition TEXT NOT NULL,
            steam_loss_milli_kg_h INTEGER NOT NULL DEFAULT 0,
            surveyed_on TEXT NOT NULL,
            notes TEXT NOT NULL DEFAULT '',
            actor TEXT,
            created_at TEXT NOT NULL
        );
        CREATE TABLE trap_repairs (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            trap_id INTEGER NOT NULL REFERENCES steam_traps (id),
            cost_cents INTEGER NOT NULL DEFAULT 0,
            repaired_on TEXT NOT NULL,
            notes TEXT NOT NULL DEFAULT '',
            actor TEXT,
            created_at TEXT NOT NULL
        );
        CREATE INDEX idx_trap_surveys_trap
            ON trap_surveys (trap_id, surveyed_on);
        CREATE INDEX idx_trap_repairs_trap
            ON trap_repairs (trap_id, repaired_on);
        """,
    ),
    (
        132,
        """
        CREATE TABLE pressure_vessels (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            location TEXT NOT NULL,
            kind TEXT NOT NULL,
            design_pressure_kpa INTEGER NOT NULL,
            nominal_thickness_milli_mm INTEGER NOT NULL,
            minimum_thickness_milli_mm INTEGER NOT NULL,
            commissioned_on TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'in_service',
            notes TEXT NOT NULL DEFAULT '',
            actor TEXT,
            created_at TEXT NOT NULL
        );
        CREATE TABLE vessel_readings (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            vessel_id INTEGER NOT NULL REFERENCES pressure_vessels (id),
            point TEXT NOT NULL DEFAULT '',
            thickness_milli_mm INTEGER NOT NULL,
            measured_on TEXT NOT NULL,
            notes TEXT NOT NULL DEFAULT '',
            actor TEXT,
            created_at TEXT NOT NULL
        );
        CREATE TABLE vessel_examinations (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            vessel_id INTEGER NOT NULL REFERENCES pressure_vessels (id),
            examination_kind TEXT NOT NULL,
            result TEXT NOT NULL,
            cost_cents INTEGER NOT NULL DEFAULT 0,
            examined_on TEXT NOT NULL,
            notes TEXT NOT NULL DEFAULT '',
            actor TEXT,
            created_at TEXT NOT NULL
        );
        CREATE INDEX idx_vessel_readings_vessel
            ON vessel_readings (vessel_id, measured_on);
        CREATE INDEX idx_vessel_examinations_vessel
            ON vessel_examinations (vessel_id, examined_on);
        """,
    ),
    (
        133,
        """
        CREATE TABLE thermography_surveys (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            asset_code TEXT NOT NULL,
            asset_kind TEXT NOT NULL,
            ambient_tenth_c INTEGER NOT NULL,
            surveyed_on TEXT NOT NULL,
            notes TEXT NOT NULL DEFAULT '',
            actor TEXT,
            created_at TEXT NOT NULL
        );
        CREATE TABLE thermography_hotspots (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            survey_id INTEGER NOT NULL REFERENCES thermography_surveys (id),
            point TEXT NOT NULL,
            temperature_tenth_c INTEGER NOT NULL,
            reference_tenth_c INTEGER NOT NULL,
            load_bp INTEGER NOT NULL DEFAULT 10000,
            severity TEXT NOT NULL,
            resolved_on TEXT,
            notes TEXT NOT NULL DEFAULT '',
            actor TEXT,
            created_at TEXT NOT NULL
        );
        CREATE INDEX idx_thermography_surveys_asset
            ON thermography_surveys (asset_code, surveyed_on);
        CREATE INDEX idx_thermography_hotspots_survey
            ON thermography_hotspots (survey_id, severity);
        """,
    ),
    (
        134,
        """
        CREATE TABLE saw_blades (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            kind TEXT NOT NULL,
            diameter_mm INTEGER NOT NULL,
            teeth INTEGER NOT NULL DEFAULT 0,
            rated_cuts INTEGER NOT NULL,
            cost_cents INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'spare',
            notes TEXT NOT NULL DEFAULT '',
            actor TEXT,
            created_at TEXT NOT NULL
        );
        CREATE TABLE blade_cuts (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            blade_id INTEGER NOT NULL REFERENCES saw_blades (id),
            part_code TEXT NOT NULL,
            cuts INTEGER NOT NULL,
            material TEXT NOT NULL DEFAULT '',
            cut_on TEXT NOT NULL,
            notes TEXT NOT NULL DEFAULT '',
            actor TEXT,
            created_at TEXT NOT NULL
        );
        CREATE TABLE blade_events (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            blade_id INTEGER NOT NULL REFERENCES saw_blades (id),
            event TEXT NOT NULL,
            cost_cents INTEGER NOT NULL DEFAULT 0,
            event_on TEXT NOT NULL,
            notes TEXT NOT NULL DEFAULT '',
            actor TEXT,
            created_at TEXT NOT NULL
        );
        CREATE INDEX idx_blade_cuts_blade ON blade_cuts (blade_id, cut_on);
        CREATE INDEX idx_blade_events_blade ON blade_events (blade_id, event_on);
        """,
    ),
    (
        135,
        """
        CREATE TABLE moulding_flasks (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            material TEXT NOT NULL,
            length_mm INTEGER NOT NULL,
            width_mm INTEGER NOT NULL,
            depth_mm INTEGER NOT NULL,
            rated_uses INTEGER NOT NULL,
            cost_cents INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'spare',
            notes TEXT NOT NULL DEFAULT '',
            actor TEXT,
            created_at TEXT NOT NULL
        );
        CREATE TABLE flask_uses (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            flask_id INTEGER NOT NULL REFERENCES moulding_flasks (id),
            mould_code TEXT NOT NULL,
            uses INTEGER NOT NULL,
            used_on TEXT NOT NULL,
            notes TEXT NOT NULL DEFAULT '',
            actor TEXT,
            created_at TEXT NOT NULL
        );
        CREATE TABLE flask_events (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            flask_id INTEGER NOT NULL REFERENCES moulding_flasks (id),
            event TEXT NOT NULL,
            cost_cents INTEGER NOT NULL DEFAULT 0,
            event_on TEXT NOT NULL,
            notes TEXT NOT NULL DEFAULT '',
            actor TEXT,
            created_at TEXT NOT NULL
        );
        CREATE INDEX idx_flask_uses_flask ON flask_uses (flask_id, used_on);
        CREATE INDEX idx_flask_events_flask ON flask_events (flask_id, event_on);
        """,
    ),
    (
        136,
        """
        CREATE TABLE ceramic_filters (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            material TEXT NOT NULL,
            pore_ppi INTEGER NOT NULL,
            size_mm INTEGER NOT NULL,
            batch TEXT NOT NULL DEFAULT '',
            cost_cents INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'in_stock',
            notes TEXT NOT NULL DEFAULT '',
            actor TEXT,
            created_at TEXT NOT NULL
        );
        CREATE TABLE filter_uses (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            filter_id INTEGER NOT NULL REFERENCES ceramic_filters (id),
            heat_code TEXT NOT NULL,
            metal_kg INTEGER NOT NULL,
            verdict TEXT NOT NULL,
            used_on TEXT NOT NULL,
            notes TEXT NOT NULL DEFAULT '',
            actor TEXT,
            created_at TEXT NOT NULL
        );
        CREATE INDEX idx_filter_uses_filter ON filter_uses (filter_id, used_on);
        CREATE INDEX idx_ceramic_filters_status ON ceramic_filters (status, material);
        """,
    ),
    (
        137,
        """
        CREATE TABLE ppe_items (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            kind TEXT NOT NULL,
            size TEXT NOT NULL DEFAULT '',
            replacement_days INTEGER NOT NULL,
            cost_cents INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'in_stock',
            notes TEXT NOT NULL DEFAULT '',
            actor TEXT,
            created_at TEXT NOT NULL
        );
        CREATE TABLE ppe_issues (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            item_id INTEGER NOT NULL REFERENCES ppe_items (id),
            employee_code TEXT NOT NULL,
            issued_on TEXT NOT NULL,
            returned_on TEXT,
            condition TEXT NOT NULL DEFAULT 'good',
            notes TEXT NOT NULL DEFAULT '',
            actor TEXT,
            created_at TEXT NOT NULL
        );
        CREATE INDEX idx_ppe_issues_item ON ppe_issues (item_id, issued_on);
        CREATE INDEX idx_ppe_items_status ON ppe_items (status, kind);
        """,
    ),
    (
        138,
        """
        CREATE TABLE lifting_slings (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            kind TEXT NOT NULL,
            rated_kg INTEGER NOT NULL,
            legs INTEGER NOT NULL DEFAULT 1,
            exam_interval_days INTEGER NOT NULL DEFAULT 180,
            cost_cents INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'in_service',
            notes TEXT NOT NULL DEFAULT '',
            actor TEXT,
            created_at TEXT NOT NULL
        );
        CREATE TABLE sling_exams (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            sling_id INTEGER NOT NULL REFERENCES lifting_slings (id),
            result TEXT NOT NULL,
            examined_on TEXT NOT NULL,
            notes TEXT NOT NULL DEFAULT '',
            actor TEXT,
            created_at TEXT NOT NULL
        );
        CREATE INDEX idx_sling_exams_sling ON sling_exams (sling_id, examined_on);
        CREATE INDEX idx_lifting_slings_status ON lifting_slings (status, kind);
        """,
    ),
    (
        139,
        """
        CREATE TABLE thermocouple_tips (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            tip_type TEXT NOT NULL,
            batch TEXT NOT NULL DEFAULT '',
            cost_cents INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'in_stock',
            notes TEXT NOT NULL DEFAULT '',
            actor TEXT,
            created_at TEXT NOT NULL
        );
        CREATE TABLE tip_readings (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            tip_id INTEGER NOT NULL REFERENCES thermocouple_tips (id),
            heat_code TEXT NOT NULL,
            reading_c INTEGER NOT NULL,
            verdict TEXT NOT NULL,
            read_on TEXT NOT NULL,
            notes TEXT NOT NULL DEFAULT '',
            actor TEXT,
            created_at TEXT NOT NULL
        );
        CREATE INDEX idx_tip_readings_tip ON tip_readings (tip_id, read_on);
        CREATE INDEX idx_thermocouple_tips_status
            ON thermocouple_tips (status, tip_type);
        """,
    ),
    (
        140,
        """
        CREATE TABLE stopper_rods (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            material TEXT NOT NULL,
            rated_heats INTEGER NOT NULL,
            cost_cents INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'in_stock',
            notes TEXT NOT NULL DEFAULT '',
            actor TEXT,
            created_at TEXT NOT NULL
        );
        CREATE TABLE rod_heats (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            rod_id INTEGER NOT NULL REFERENCES stopper_rods (id),
            heat_code TEXT NOT NULL,
            verdict TEXT NOT NULL,
            used_on TEXT NOT NULL,
            notes TEXT NOT NULL DEFAULT '',
            actor TEXT,
            created_at TEXT NOT NULL
        );
        CREATE INDEX idx_rod_heats_rod ON rod_heats (rod_id, used_on);
        CREATE INDEX idx_stopper_rods_status ON stopper_rods (status, material);
        """,
    ),
)

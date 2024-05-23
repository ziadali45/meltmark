"""Shop-depth schema migrations (22 onwards): pattern shop, core
shop and refractory. Append-only; SQL text is byte-identical to the
shipped migrations it was split from."""

from meltmark.migrations_core import ACTOR_CREATED, CREATED, ID_CODE

SHOP_MIGRATIONS: tuple[tuple[int, str], ...] = (
    (
        22,
        f"""
        CREATE TABLE tooling_profiles (
            tooling_id INTEGER PRIMARY KEY REFERENCES tooling(id),
            storage_location TEXT NOT NULL DEFAULT '',
            purchase_cost_cents INTEGER NOT NULL DEFAULT 0,
            expected_castings INTEGER, acquired_on TEXT,
            notes TEXT NOT NULL DEFAULT '');
        CREATE TABLE tooling_inspections (
            {ID_CODE}
            tooling_id INTEGER NOT NULL REFERENCES tooling(id),
            kind TEXT NOT NULL, result TEXT NOT NULL,
            inspected_on TEXT NOT NULL, next_due_on TEXT,
            inspector TEXT NOT NULL DEFAULT '',
            notes TEXT NOT NULL DEFAULT '', {CREATED});
        CREATE TABLE tooling_repairs (
            {ID_CODE}
            tooling_id INTEGER NOT NULL REFERENCES tooling(id),
            description TEXT NOT NULL, cost_cents INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'open', started_on TEXT NOT NULL,
            completed_on TEXT, vendor TEXT NOT NULL DEFAULT '',
            {CREATED});
        CREATE TABLE tooling_dimensions (
            id INTEGER PRIMARY KEY,
            tooling_id INTEGER NOT NULL REFERENCES tooling(id),
            name TEXT NOT NULL, nominal_um INTEGER NOT NULL,
            tolerance_um INTEGER NOT NULL, UNIQUE (tooling_id, name));
        CREATE TABLE tooling_dimension_readings (
            {ID_CODE}
            dimension_id INTEGER NOT NULL REFERENCES tooling_dimensions(id),
            measured_um INTEGER NOT NULL, verdict TEXT NOT NULL,
            measured_on TEXT NOT NULL, actor TEXT NOT NULL,
            {CREATED});
        CREATE TABLE tooling_usage (
            {ID_CODE}
            tooling_id INTEGER NOT NULL REFERENCES tooling(id),
            mold_id INTEGER REFERENCES molds(id),
            castings INTEGER NOT NULL, used_on TEXT NOT NULL,
            actor TEXT NOT NULL, notes TEXT NOT NULL DEFAULT '',
            {CREATED});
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
        f"""
        CREATE TABLE core_machines (
            {ID_CODE}
            name TEXT NOT NULL, kind TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'available',
            capacity_per_hour INTEGER NOT NULL DEFAULT 0,
            {CREATED});
        CREATE TABLE core_recipes (
            {ID_CODE}
            name TEXT NOT NULL, binder_kind TEXT NOT NULL,
            binder_bp INTEGER NOT NULL, moisture_bp INTEGER NOT NULL DEFAULT 0,
            cure_temp_c INTEGER, cure_minutes INTEGER,
            status TEXT NOT NULL DEFAULT 'active', {CREATED});
        CREATE TABLE core_production (
            {ID_CODE}
            machine_id INTEGER REFERENCES core_machines(id),
            recipe_id INTEGER REFERENCES core_recipes(id),
            core_box_id INTEGER REFERENCES tooling(id),
            part_number TEXT NOT NULL, quantity_good INTEGER NOT NULL,
            quantity_scrap INTEGER NOT NULL DEFAULT 0,
            sand_g INTEGER NOT NULL DEFAULT 0,
            produced_on TEXT NOT NULL, actor TEXT NOT NULL,
            {CREATED});
        CREATE TABLE core_defects (
            {ID_CODE}
            production_id INTEGER NOT NULL REFERENCES core_production(id),
            reason TEXT NOT NULL, quantity INTEGER NOT NULL,
            notes TEXT NOT NULL DEFAULT '', {CREATED});
        CREATE TABLE core_issues (
            {ID_CODE}
            part_number TEXT NOT NULL,
            mold_id INTEGER NOT NULL REFERENCES molds(id),
            quantity INTEGER NOT NULL, issued_on TEXT NOT NULL,
            {ACTOR_CREATED});
        CREATE TABLE core_assembly_checks (
            {ID_CODE}
            mold_id INTEGER NOT NULL REFERENCES molds(id),
            part_number TEXT NOT NULL DEFAULT '',
            required_cores INTEGER NOT NULL, found_cores INTEGER NOT NULL,
            verdict TEXT NOT NULL, checked_on TEXT NOT NULL,
            actor TEXT NOT NULL, notes TEXT NOT NULL DEFAULT '',
            {CREATED});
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
        f"""
        CREATE TABLE refractory_materials (
            {ID_CODE}
            name TEXT NOT NULL, kind TEXT NOT NULL,
            cost_cents_per_kg INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'active', {CREATED});
        CREATE TABLE furnace_campaigns (
            {ID_CODE}
            furnace_id INTEGER NOT NULL REFERENCES furnaces(id),
            status TEXT NOT NULL DEFAULT 'active',
            started_on TEXT NOT NULL, ended_on TEXT, end_reason TEXT,
            start_lining_heats INTEGER NOT NULL DEFAULT 0,
            end_lining_heats INTEGER, heat_limit INTEGER,
            min_thickness_tenth_mm INTEGER, max_days INTEGER,
            notes TEXT NOT NULL DEFAULT '', {CREATED});
        CREATE TABLE refractory_consumption (
            {ID_CODE}
            campaign_id INTEGER NOT NULL REFERENCES furnace_campaigns(id),
            material_id INTEGER NOT NULL REFERENCES refractory_materials(id),
            use_kind TEXT NOT NULL, mass_g INTEGER NOT NULL,
            cost_cents INTEGER NOT NULL, used_on TEXT NOT NULL,
            {ACTOR_CREATED});
        CREATE TABLE lining_readings (
            {ID_CODE}
            campaign_id INTEGER NOT NULL REFERENCES furnace_campaigns(id),
            location TEXT NOT NULL, thickness_tenth_mm INTEGER NOT NULL,
            measured_on TEXT NOT NULL, actor TEXT NOT NULL,
            notes TEXT NOT NULL DEFAULT '', {CREATED});
        CREATE TABLE power_readings (
            {ID_CODE}
            furnace_id INTEGER NOT NULL REFERENCES furnaces(id),
            heat_id INTEGER REFERENCES heats(id), kind TEXT NOT NULL,
            voltage_v INTEGER, current_tenth_a INTEGER,
            power_tenth_kw INTEGER, frequency_hz INTEGER,
            recorded_at TEXT NOT NULL, actor TEXT NOT NULL,
            notes TEXT NOT NULL DEFAULT '', {CREATED});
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
        f"""
        CREATE TABLE spc_series (
            {ID_CODE}
            name TEXT NOT NULL, kind TEXT NOT NULL,
            alloy_id INTEGER REFERENCES alloys(id),
            part_number TEXT NOT NULL DEFAULT '',
            unit TEXT NOT NULL DEFAULT '',
            lsl_milli INTEGER, usl_milli INTEGER, target_milli INTEGER,
            {CREATED},
            status TEXT NOT NULL DEFAULT 'active');
        CREATE TABLE spc_points (
            {ID_CODE}
            series_id INTEGER NOT NULL REFERENCES spc_series(id),
            value_milli INTEGER NOT NULL, measured_at TEXT NOT NULL,
            source_ref TEXT NOT NULL DEFAULT '', actor TEXT NOT NULL,
            {CREATED});
        CREATE INDEX idx_spc_points_series ON spc_points (series_id, measured_at);
        CREATE INDEX idx_spc_series_alloy ON spc_series (alloy_id, kind);
        CREATE INDEX idx_spc_series_part ON spc_series (part_number, kind);
        """,
    ),
    (
        26,
        f"""
        CREATE TABLE count_sessions (
            {ID_CODE}
            kind TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'scheduled',
            scheduled_on TEXT NOT NULL, counted_by TEXT NOT NULL DEFAULT '',
            notes TEXT NOT NULL DEFAULT '', {CREATED},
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
            {ID_CODE}
            item_kind TEXT NOT NULL, item_code TEXT NOT NULL,
            delta_qty INTEGER NOT NULL, reason TEXT NOT NULL,
            approved_by TEXT NOT NULL, actor TEXT NOT NULL,
            {CREATED});
        CREATE INDEX idx_count_lines_session ON count_lines (session_id, status);
        CREATE INDEX idx_inventory_adjustments_item
            ON inventory_adjustments (item_kind, item_code);
        """,
    ),
    (
        27,
        f"""
        CREATE TABLE standard_costs (
            {ID_CODE}
            part_number TEXT NOT NULL,
            alloy_id INTEGER REFERENCES alloys(id),
            material_cents INTEGER NOT NULL DEFAULT 0,
            sand_cents INTEGER NOT NULL DEFAULT 0,
            lab_cents INTEGER NOT NULL DEFAULT 0,
            labour_cents INTEGER NOT NULL DEFAULT 0,
            energy_cents INTEGER NOT NULL DEFAULT 0,
            tooling_cents INTEGER NOT NULL DEFAULT 0,
            overhead_bp INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'active', {CREATED});
        CREATE TABLE cost_rates (
            {ID_CODE}
            lab_reading_cents INTEGER NOT NULL DEFAULT 0,
            overhead_bp INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'active', {CREATED});
        CREATE INDEX idx_standard_costs_part
            ON standard_costs (part_number, status);
        """,
    ),
    (
        28,
        f"""
        CREATE TABLE count_schedules (
            {ID_CODE}
            item_kind TEXT NOT NULL, interval_days INTEGER NOT NULL,
            next_due_on TEXT NOT NULL, last_session_code TEXT,
            status TEXT NOT NULL DEFAULT 'active',
            actor TEXT NOT NULL, notes TEXT NOT NULL DEFAULT '',
            {CREATED});
        CREATE INDEX idx_count_schedules_due
            ON count_schedules (status, next_due_on);
        """,
    ),
    (
        29,
        f"""
        CREATE TABLE part_revisions (
            {ID_CODE}
            part_number TEXT NOT NULL, revision TEXT NOT NULL,
            description TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'draft',
            effective_from TEXT, effective_to TEXT,
            serial_cut_in TEXT NOT NULL DEFAULT '',
            superseded_by TEXT NOT NULL DEFAULT '',
            {ACTOR_CREATED},
            UNIQUE (part_number, revision));
        CREATE TABLE engineering_changes (
            {ID_CODE}
            kind TEXT NOT NULL DEFAULT 'request',
            title TEXT NOT NULL, part_number TEXT NOT NULL,
            from_revision TEXT NOT NULL DEFAULT '',
            to_revision TEXT NOT NULL,
            reason TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'draft',
            requested_by TEXT NOT NULL, approved_by TEXT NOT NULL DEFAULT '',
            decision_reason TEXT NOT NULL DEFAULT '',
            effective_from TEXT, serial_cut_in TEXT NOT NULL DEFAULT '',
            decided_at TEXT, implemented_at TEXT,
            {ACTOR_CREATED});
        CREATE TABLE change_impacts (
            {ID_CODE}
            change_id INTEGER NOT NULL REFERENCES engineering_changes(id),
            area TEXT NOT NULL, detail TEXT NOT NULL,
            disposition TEXT NOT NULL DEFAULT 'none',
            owner TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'open',
            completed_by TEXT NOT NULL DEFAULT '', completed_at TEXT,
            {ACTOR_CREATED});
        CREATE INDEX idx_part_revisions_part
            ON part_revisions (part_number, status);
        CREATE INDEX idx_changes_part
            ON engineering_changes (part_number, status);
        CREATE INDEX idx_change_impacts_change
            ON change_impacts (change_id, status);
        """,
    ),
)

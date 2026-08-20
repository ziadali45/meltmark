"""Core schema migrations (1 onwards): reference data, orders,
heats and the audit trail. Append-only; SQL text is byte-identical
to the shipped migrations it was split from."""

from meltmark import migrations_columns as columns
from meltmark.migrations_columns import STATUS_ACTIVE as _STATUS_ACTIVE
from meltmark.migrations_columns import STATUS_AVAILABLE as _STATUS_AVAILABLE
from meltmark.migrations_columns import STATUS_OPEN_COL as _STATUS_OPEN_COL
from meltmark.migrations_columns import STATUS_PENDING as _STATUS_PENDING
from meltmark.migrations_columns import STATUS_PLANNED as _STATUS_PLANNED

CODE = "code TEXT NOT NULL UNIQUE,"
CREATED = "created_at TEXT NOT NULL"
ID_CODE = "id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,"
ACTOR_CREATED = "actor TEXT NOT NULL, created_at TEXT NOT NULL"

CORE_MIGRATIONS: tuple[tuple[int, str], ...] = (
    (
        1,
        f"""
        CREATE TABLE alloys (
            id INTEGER PRIMARY KEY,
            {CODE}
            name TEXT NOT NULL,
            family TEXT NOT NULL,
            {_STATUS_ACTIVE}
            melt_temp_c INTEGER,
            pour_temp_c INTEGER,
            {CREATED}
        );
        CREATE TABLE chemistry (
            {columns.ALLOY_ID_NN}
            element TEXT NOT NULL,
            min_bp INTEGER NOT NULL,
            max_bp INTEGER NOT NULL,
            target_bp INTEGER,
            PRIMARY KEY (alloy_id, element)
        );
        CREATE TABLE customers (
            id INTEGER PRIMARY KEY,
            {CODE}
            name TEXT NOT NULL,
            contact TEXT NOT NULL DEFAULT '',
            {CREATED}
        );
        CREATE TABLE tooling (
            id INTEGER PRIMARY KEY,
            {CODE}
            kind TEXT NOT NULL,
            name TEXT NOT NULL,
            {columns.ALLOY_ID}
            cavities INTEGER NOT NULL DEFAULT 1,
            material TEXT NOT NULL DEFAULT 'other',
            {_STATUS_AVAILABLE}
            {CREATED}
        );
        CREATE TABLE furnaces (
            id INTEGER PRIMARY KEY,
            {CODE}
            name TEXT NOT NULL,
            kind TEXT NOT NULL,
            capacity_g INTEGER NOT NULL,
            {_STATUS_AVAILABLE}
            lining_heats INTEGER NOT NULL DEFAULT 0,
            lining_limit INTEGER,
            {CREATED}
        );
        CREATE TABLE orders (
            id INTEGER PRIMARY KEY,
            {CODE}
            {columns.CUSTOMER_ID}
            {columns.ALLOY_ID_NN}
            tooling_id INTEGER REFERENCES tooling(id),
            {columns.PART_NUMBER}
            revision TEXT NOT NULL DEFAULT 'A',
            {columns.QUANTITY}
            casting_weight_g INTEGER NOT NULL,
            unit_price_cents INTEGER NOT NULL,
            due_date TEXT,
            {columns.STATUS_DRAFT}
            {CREATED}
        );
        CREATE TABLE heats (
            id INTEGER PRIMARY KEY,
            {CODE}
            furnace_id INTEGER NOT NULL REFERENCES furnaces(id),
            {columns.ALLOY_ID_NN}
            {_STATUS_PLANNED}
            poured_g INTEGER,
            good_g INTEGER,
            returns_g INTEGER,
            {CREATED}
        );
        CREATE TABLE charge_lines (
            id INTEGER PRIMARY KEY,
            {columns.HEAT_ID_NN}
            kind TEXT NOT NULL,
            {columns.DESCRIPTION}
            {columns.MASS_G}
            cost_cents_per_kg INTEGER NOT NULL DEFAULT 0
        );
        CREATE TABLE audit (
            id INTEGER PRIMARY KEY,
            actor TEXT NOT NULL,
            action TEXT NOT NULL,
            entity TEXT NOT NULL,
            entity_code TEXT NOT NULL,
            detail TEXT NOT NULL DEFAULT '',
            {CREATED}
        );
        """,
    ),
    (
        2,
        f"""
        CREATE TABLE molds (
            id INTEGER PRIMARY KEY,
            {CODE}
            order_id INTEGER NOT NULL REFERENCES orders(id),
            pattern_id INTEGER REFERENCES tooling(id),
            {columns.ALLOY_ID_NN}
            cavities INTEGER NOT NULL,
            casting_g INTEGER NOT NULL,
            gating_g INTEGER NOT NULL DEFAULT 0,
            riser_g INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'prepared',
            {columns.HEAT_ID}
            poured_g INTEGER,
            {CREATED},
            poured_at TEXT,
            shakeout_at TEXT
        );
        CREATE TABLE cores (
            id INTEGER PRIMARY KEY,
            {CODE}
            mold_id INTEGER NOT NULL REFERENCES molds(id),
            core_box_id INTEGER REFERENCES tooling(id),
            {columns.QUANTITY}
            sand_g INTEGER NOT NULL,
            binder_g INTEGER NOT NULL,
            binder_kind TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'made',
            {CREATED}
        );
        """,
    ),
    (
        3,
        f"""
        CREATE TABLE ladles (
            id INTEGER PRIMARY KEY,
            {CODE}
            name TEXT NOT NULL,
            capacity_g INTEGER NOT NULL,
            {_STATUS_AVAILABLE}
            lining_heats INTEGER NOT NULL DEFAULT 0,
            lining_limit INTEGER,
            preheat_temp_c INTEGER,
            last_preheat_at TEXT,
            {CREATED}
        );
        CREATE TABLE pours (
            id INTEGER PRIMARY KEY,
            {CODE}
            {columns.HEAT_ID_NN}
            ladle_id INTEGER NOT NULL REFERENCES ladles(id),
            {_STATUS_OPEN_COL}
            initial_temp_c INTEGER,
            leftover_g INTEGER,
            started_at TEXT NOT NULL,
            finished_at TEXT,
            {CREATED}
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
            {columns.HEAT_ID_NN}
            {columns.MASS_G}
            {CREATED}
        );
        """,
    ),
    (
        4,
        f"""
        CREATE TABLE lots (
            id INTEGER PRIMARY KEY,
            {CODE}
            mold_id INTEGER NOT NULL UNIQUE REFERENCES molds(id),
            order_id INTEGER NOT NULL REFERENCES orders(id),
            {columns.HEAT_ID}
            quantity_good INTEGER NOT NULL,
            quantity_scrap INTEGER NOT NULL DEFAULT 0,
            scrap_reason TEXT,
            status TEXT NOT NULL DEFAULT 'in_route',
            {CREATED}
        );
        CREATE TABLE route_steps (
            id INTEGER PRIMARY KEY,
            {columns.LOT_ID_NN}
            step TEXT NOT NULL,
            sequence INTEGER NOT NULL,
            attempt INTEGER NOT NULL DEFAULT 1,
            {_STATUS_PENDING}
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
        f"""
        ALTER TABLE alloys ADD COLUMN hardness_min_hb INTEGER;
        ALTER TABLE alloys ADD COLUMN hardness_max_hb INTEGER;
        CREATE TABLE treatment_units (
            id INTEGER PRIMARY KEY,
            {CODE}
            name TEXT NOT NULL,
            kind TEXT NOT NULL,
            max_load_g INTEGER NOT NULL,
            {_STATUS_AVAILABLE}
            {CREATED}
        );
        CREATE TABLE treatment_cycles (
            id INTEGER PRIMARY KEY,
            {CODE}
            unit_id INTEGER NOT NULL REFERENCES treatment_units(id),
            {columns.LOT_ID_NN}
            kind TEXT NOT NULL,
            {_STATUS_PLANNED}
            planned_start TEXT NOT NULL,
            planned_end TEXT NOT NULL,
            actual_start TEXT,
            actual_end TEXT,
            peak_temp_c INTEGER NOT NULL,
            soak_minutes INTEGER NOT NULL,
            load_g INTEGER NOT NULL,
            hardness_hb INTEGER,
            {CREATED}
        );
        """,
    ),
    (
        6,
        f"""
        CREATE TABLE inspection_plans (
            id INTEGER PRIMARY KEY,
            {CODE}
            {columns.PART_NUMBER}
            {columns.ALLOY_ID_NN}
            revision INTEGER NOT NULL DEFAULT 1,
            sample_size INTEGER NOT NULL DEFAULT 1,
            {_STATUS_ACTIVE}
            {CREATED}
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
            {CODE}
            {columns.LOT_ID_NN}
            plan_id INTEGER NOT NULL REFERENCES inspection_plans(id),
            {_STATUS_OPEN_COL}
            decision_reason TEXT,
            {CREATED},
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
            {CREATED},
            UNIQUE (inspection_id, check_id)
        );
        CREATE TABLE nonconformances (
            id INTEGER PRIMARY KEY,
            {CODE}
            inspection_id INTEGER REFERENCES inspections(id),
            {columns.LOT_ID_NN}
            reason_code TEXT NOT NULL,
            severity TEXT NOT NULL,
            {_STATUS_OPEN_COL}
            disposition TEXT,
            {columns.DESCRIPTION}
            {CREATED},
            closed_at TEXT,
            closed_by TEXT,
            closure_note TEXT
        );
        """,
    ),
    (
        7,
        f"""
        CREATE TABLE material_lots (
            id INTEGER PRIMARY KEY,
            {CODE}
            kind TEXT NOT NULL,
            supplier TEXT NOT NULL,
            grade TEXT NOT NULL DEFAULT '',
            {columns.ALLOY_ID}
            received_g INTEGER NOT NULL,
            remaining_g INTEGER NOT NULL,
            cost_cents_per_kg INTEGER NOT NULL DEFAULT 0,
            reorder_g INTEGER NOT NULL DEFAULT 0,
            received_at TEXT NOT NULL,
            {CREATED}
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
            {columns.HEAT_ID_NN}
            {columns.MASS_G}
            mode TEXT NOT NULL,
            {CREATED}
        );
        CREATE TABLE material_adjustments (
            id INTEGER PRIMARY KEY,
            lot_id INTEGER NOT NULL REFERENCES material_lots(id),
            delta_g INTEGER NOT NULL,
            reason TEXT NOT NULL,
            actor TEXT NOT NULL,
            {CREATED}
        );
        ALTER TABLE charge_lines ADD COLUMN material_lot_id INTEGER
            REFERENCES material_lots(id);
        """,
    ),
    (
        8,
        f"""
        CREATE TABLE meter_readings (
            id INTEGER PRIMARY KEY,
            {columns.ASSET_KIND}
            {columns.ASSET_CODE}
            reading_milli_kwh INTEGER NOT NULL,
            recorded_at TEXT NOT NULL,
            actor TEXT NOT NULL,
            {CREATED}
        );
        CREATE TABLE energy_entries (
            id INTEGER PRIMARY KEY,
            source_kind TEXT NOT NULL,
            {columns.HEAT_ID}
            cycle_id INTEGER REFERENCES treatment_cycles(id),
            {columns.ASSET_KIND}
            {columns.ASSET_CODE}
            milli_kwh INTEGER NOT NULL,
            price_cents_per_kwh INTEGER NOT NULL DEFAULT 0,
            recorded_at TEXT NOT NULL,
            {CREATED},
            CHECK ((heat_id IS NULL) != (cycle_id IS NULL))
        );
        """,
    ),
    (
        9,
        f"""
        CREATE TABLE maintenance_plans (
            id INTEGER PRIMARY KEY,
            {CODE}
            {columns.ASSET_KIND}
            {columns.ASSET_CODE}
            title TEXT NOT NULL,
            interval_days INTEGER,
            interval_heats INTEGER,
            lining_threshold INTEGER,
            baseline_heats INTEGER NOT NULL DEFAULT 0,
            last_done_at TEXT,
            next_due_at TEXT,
            {_STATUS_ACTIVE}
            {CREATED}
        );
        CREATE TABLE work_orders (
            id INTEGER PRIMARY KEY,
            {CODE}
            plan_id INTEGER REFERENCES maintenance_plans(id),
            {columns.ASSET_KIND}
            {columns.ASSET_CODE}
            kind TEXT NOT NULL,
            title TEXT NOT NULL,
            {_STATUS_OPEN_COL}
            due_at TEXT,
            started_at TEXT,
            completed_at TEXT,
            downtime_minutes INTEGER,
            {columns.NOTES_COL}
            {CREATED}
        );
        CREATE TABLE relining_records (
            id INTEGER PRIMARY KEY,
            work_order_id INTEGER NOT NULL UNIQUE REFERENCES work_orders(id),
            {columns.ASSET_KIND}
            {columns.ASSET_CODE}
            previous_heats INTEGER NOT NULL,
            lining_limit INTEGER,
            completed_at TEXT NOT NULL,
            actor TEXT NOT NULL
        );
        """,
    ),
    (
        10,
        f"""
        CREATE TABLE rate_cards (
            id INTEGER PRIMARY KEY,
            {CODE}
            name TEXT NOT NULL,
            material_cents_per_kg INTEGER NOT NULL,
            energy_milli_kwh_per_kg INTEGER NOT NULL,
            energy_cents_per_kwh INTEGER NOT NULL,
            labour_minutes_per_unit INTEGER NOT NULL,
            labour_cents_per_minute INTEGER NOT NULL,
            overhead_bp INTEGER NOT NULL DEFAULT 0,
            {_STATUS_ACTIVE}
            {CREATED}
        );
        CREATE TABLE quotations (
            id INTEGER PRIMARY KEY,
            {CODE}
            {columns.CUSTOMER_ID}
            rate_card_id INTEGER REFERENCES rate_cards(id),
            {columns.STATUS_DRAFT}
            valid_until TEXT NOT NULL,
            lead_time_days INTEGER NOT NULL,
            {columns.NOTES_COL}
            decided_at TEXT,
            {CREATED}
        );
        CREATE TABLE quote_lines (
            id INTEGER PRIMARY KEY,
            quote_id INTEGER NOT NULL REFERENCES quotations(id),
            line_no INTEGER NOT NULL,
            {columns.PART_NUMBER}
            revision TEXT NOT NULL DEFAULT 'A',
            {columns.ALLOY_ID_NN}
            tooling_id INTEGER REFERENCES tooling(id),
            {columns.QUANTITY}
            casting_weight_g INTEGER NOT NULL,
            unit_price_cents INTEGER NOT NULL,
            tooling_charge_cents INTEGER NOT NULL DEFAULT 0,
            lead_time_days INTEGER,
            order_id INTEGER REFERENCES orders(id),
            UNIQUE (quote_id, line_no)
        );
        """,
    ),
)

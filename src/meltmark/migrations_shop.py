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
)

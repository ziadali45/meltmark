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
)

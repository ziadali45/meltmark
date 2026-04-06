"""Append-only schema migrations continuing the plant
sequence. Never edit a shipped migration."""

PLANT_MID_MIGRATIONS: tuple[tuple[int, str], ...] = (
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
)

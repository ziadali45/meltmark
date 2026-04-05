"""Append-only schema migrations continuing the plant
sequence. Never edit a shipped migration."""

PLANT_TAIL_MIGRATIONS: tuple[tuple[int, str], ...] = (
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

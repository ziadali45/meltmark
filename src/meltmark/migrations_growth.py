"""Append-only schema migrations for the growth modules, continuing
the single sequence in migrations.py. Never edit a shipped
migration; add the next number here."""

_ID_CODE = "id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,"
_ACTOR = "actor TEXT NOT NULL, created_at TEXT NOT NULL"

GROWTH_MIGRATIONS: tuple[tuple[int, str], ...] = (
    (
        75,
        f"""
        CREATE TABLE ndt_examinations (
            {_ID_CODE}
            lot_id INTEGER REFERENCES lots(id),
            part_number TEXT NOT NULL,
            method TEXT NOT NULL,
            standard TEXT NOT NULL DEFAULT '',
            inspector TEXT NOT NULL DEFAULT '',
            examined_on TEXT NOT NULL,
            quantity INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'open',
            result TEXT,
            completed_on TEXT,
            notes TEXT NOT NULL DEFAULT '',
            {_ACTOR});
        CREATE TABLE ndt_indications (
            {_ID_CODE}
            examination_id INTEGER NOT NULL REFERENCES ndt_examinations(id),
            kind TEXT NOT NULL,
            size_milli_mm INTEGER NOT NULL DEFAULT 0,
            location TEXT NOT NULL DEFAULT '',
            disposition TEXT NOT NULL,
            {_ACTOR});
        CREATE INDEX idx_ndt_examinations_part
            ON ndt_examinations (part_number, method, status);
        CREATE INDEX idx_ndt_indications_exam
            ON ndt_indications (examination_id, disposition);
        """,
    ),
)

"""Append-only schema migrations continuing the growth
sequence. Never edit a shipped migration."""

_ID_CODE = "id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,"
_ACTOR = "actor TEXT NOT NULL, created_at TEXT NOT NULL"
_NOTES_COL = "notes TEXT NOT NULL DEFAULT '',"

GROWTH_MID_MIGRATIONS: tuple[tuple[int, str], ...] = (
    (
        90,
        f"""
        CREATE TABLE loto_procedures (
            {_ID_CODE}
            equipment TEXT NOT NULL,
            area TEXT NOT NULL DEFAULT '',
            revision INTEGER NOT NULL DEFAULT 1,
            status TEXT NOT NULL DEFAULT 'draft',
            reviewed_on TEXT,
            next_review_due_on TEXT,
            {_NOTES_COL}
            {_ACTOR});
        CREATE TABLE loto_energy_sources (
            {_ID_CODE}
            procedure_id INTEGER NOT NULL REFERENCES loto_procedures(id),
            energy_kind TEXT NOT NULL,
            isolation_point TEXT NOT NULL,
            lock_device TEXT NOT NULL DEFAULT '',
            verification TEXT NOT NULL DEFAULT '',
            {_ACTOR});
        CREATE TABLE loto_audits (
            {_ID_CODE}
            procedure_id INTEGER NOT NULL REFERENCES loto_procedures(id),
            auditor TEXT NOT NULL,
            audited_on TEXT NOT NULL,
            result TEXT NOT NULL,
            findings INTEGER NOT NULL DEFAULT 0,
            {_ACTOR});
        CREATE INDEX idx_loto_sources_procedure
            ON loto_energy_sources (procedure_id, energy_kind);
        CREATE INDEX idx_loto_audits_procedure
            ON loto_audits (procedure_id, audited_on);
        """,
    ),
)

"""Growth-sequence migration 90: lockout/tagout procedures
and their steps. Append-only; never edit a shipped
migration."""

from meltmark.migrations_columns import ACTOR as _ACTOR
from meltmark.migrations_columns import AREA_DEFAULT as _AREA_DEFAULT
from meltmark.migrations_columns import ID_CODE as _ID_CODE
from meltmark.migrations_columns import NOTES_COL as _NOTES_COL
from meltmark.migrations_columns import STATUS_DRAFT as _STATUS_DRAFT

GROWTH_MID_MIGRATIONS: tuple[tuple[int, str], ...] = (
    (
        90,
        f"""
        CREATE TABLE loto_procedures (
            {_ID_CODE}
            equipment TEXT NOT NULL,
            {_AREA_DEFAULT}
            revision INTEGER NOT NULL DEFAULT 1,
            {_STATUS_DRAFT}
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

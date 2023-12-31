"""Append-only schema migrations for the operations-depth modules,
continuing the single sequence in migrations.py. Never edit a shipped
migration; add the next number here."""

_ID_CODE = "id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,"
_ACTOR = "actor TEXT NOT NULL, created_at TEXT NOT NULL"

DEPTH_MIGRATIONS: tuple[tuple[int, str], ...] = (
    (
        60,
        f"""
        CREATE TABLE quality_agreements (
            {_ID_CODE}
            customer_id INTEGER NOT NULL REFERENCES customers(id),
            part_number TEXT NOT NULL DEFAULT '',
            title TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'draft',
            effective_from TEXT NOT NULL,
            effective_to TEXT,
            review_due_on TEXT,
            owner TEXT NOT NULL DEFAULT '',
            {_ACTOR});
        CREATE TABLE agreement_clauses (
            {_ID_CODE}
            agreement_id INTEGER NOT NULL REFERENCES quality_agreements(id),
            clause_kind TEXT NOT NULL,
            limit_value INTEGER,
            description TEXT NOT NULL DEFAULT '',
            {_ACTOR},
            UNIQUE (agreement_id, clause_kind));
        CREATE TABLE agreement_reviews (
            {_ID_CODE}
            agreement_id INTEGER NOT NULL REFERENCES quality_agreements(id),
            reviewed_on TEXT NOT NULL,
            reviewer TEXT NOT NULL,
            outcome TEXT NOT NULL,
            measured_ppm INTEGER,
            notes TEXT NOT NULL DEFAULT '',
            {_ACTOR});
        CREATE INDEX idx_agreements_customer
            ON quality_agreements (customer_id, status);
        CREATE INDEX idx_agreement_reviews_agreement
            ON agreement_reviews (agreement_id, reviewed_on);
        """,
    ),
)

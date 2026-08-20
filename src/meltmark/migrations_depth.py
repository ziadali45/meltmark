"""Append-only schema migrations for the operations-depth modules,
continuing the single sequence in migrations.py. Never edit a shipped
migration; add the next number here."""

from meltmark import migrations_columns as columns
from meltmark.migrations_columns import CUSTOMER_CODE_DEFAULT as _CUSTOMER_CODE_DEFAULT
from meltmark.migrations_columns import OWNER_DEFAULT as _OWNER_DEFAULT
from meltmark.migrations_columns import PART_NUMBER_DEFAULT as _PART_NUMBER_DEFAULT
from meltmark.migrations_columns import REFERENCE_DEFAULT as _REFERENCE_DEFAULT
from meltmark.migrations_columns import STATUS_ACTIVE as _STATUS_ACTIVE
from meltmark.migrations_columns import STATUS_OPEN_COL as _STATUS_OPEN_COL
from meltmark.migrations_columns import STATUS_PENDING as _STATUS_PENDING
from meltmark.migrations_columns import STATUS_PLANNED as _STATUS_PLANNED
from meltmark.migrations_columns import TOOLING_ID_NN as _TOOLING_ID_NN

_ID_CODE = "id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,"
_ACTOR = "actor TEXT NOT NULL, created_at TEXT NOT NULL"

DEPTH_MIGRATIONS: tuple[tuple[int, str], ...] = (
    (
        60,
        f"""
        CREATE TABLE quality_agreements (
            {_ID_CODE}
            {columns.CUSTOMER_ID}
            {_PART_NUMBER_DEFAULT}
            title TEXT NOT NULL,
            {columns.STATUS_DRAFT}
            effective_from TEXT NOT NULL,
            effective_to TEXT,
            review_due_on TEXT,
            {_OWNER_DEFAULT}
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
            {columns.NOTES_COL}
            {_ACTOR});
        CREATE INDEX idx_agreements_customer
            ON quality_agreements (customer_id, status);
        CREATE INDEX idx_agreement_reviews_agreement
            ON agreement_reviews (agreement_id, reviewed_on);
        """,
    ),
    (
        61,
        f"""
        CREATE TABLE uncertainty_budgets (
            {_ID_CODE}
            instrument_id INTEGER NOT NULL REFERENCES instruments(id),
            measured_on TEXT NOT NULL,
            measurand TEXT NOT NULL,
            coverage_k INTEGER NOT NULL DEFAULT 2,
            {columns.NOTES_COL}
            {_ACTOR});
        CREATE TABLE uncertainty_components (
            {_ID_CODE}
            budget_id INTEGER NOT NULL REFERENCES uncertainty_budgets(id),
            source TEXT NOT NULL,
            distribution TEXT NOT NULL,
            half_width_milli INTEGER NOT NULL,
            basis TEXT NOT NULL DEFAULT '',
            {_ACTOR},
            UNIQUE (budget_id, source));
        CREATE INDEX idx_budgets_instrument
            ON uncertainty_budgets (instrument_id, measured_on);
        CREATE INDEX idx_components_budget
            ON uncertainty_components (budget_id, source);
        """,
    ),
    (
        62,
        f"""
        CREATE TABLE moulding_lines (
            {_ID_CODE}
            name TEXT NOT NULL,
            {_STATUS_ACTIVE}
            shift_minutes INTEGER NOT NULL DEFAULT 450,
            planned_downtime_minutes INTEGER NOT NULL DEFAULT 30,
            {_ACTOR});
        CREATE TABLE line_stations (
            {_ID_CODE}
            line_id INTEGER NOT NULL REFERENCES moulding_lines(id),
            sequence INTEGER NOT NULL,
            station_kind TEXT NOT NULL,
            cycle_seconds INTEGER NOT NULL,
            operators INTEGER NOT NULL DEFAULT 1,
            parallel_units INTEGER NOT NULL DEFAULT 1,
            {_ACTOR},
            UNIQUE (line_id, sequence));
        CREATE INDEX idx_stations_line
            ON line_stations (line_id, sequence);
        """,
    ),
    (
        63,
        f"""
        CREATE TABLE supplier_ppap_links (
            {_ID_CODE}
            {columns.SUPPLIER_ID}
            submission_id INTEGER REFERENCES ppap_submissions(id),
            {_PART_NUMBER_DEFAULT}
            scope TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'required',
            due_on TEXT,
            approved_on TEXT,
            expires_on TEXT,
            {_REFERENCE_DEFAULT}
            {_ACTOR});
        CREATE INDEX idx_supplier_ppap_supplier
            ON supplier_ppap_links (supplier_id, status);
        CREATE INDEX idx_supplier_ppap_submission
            ON supplier_ppap_links (submission_id);
        """,
    ),
    (
        64,
        f"""
        CREATE TABLE special_characteristics (
            {_ID_CODE}
            {columns.PART_NUMBER}
            name TEXT NOT NULL,
            class TEXT NOT NULL,
            control_method TEXT NOT NULL,
            reaction_plan TEXT NOT NULL,
            specification TEXT NOT NULL DEFAULT '',
            source TEXT NOT NULL DEFAULT '',
            {_STATUS_ACTIVE}
            {_ACTOR});
        CREATE INDEX idx_special_characteristics_part
            ON special_characteristics (part_number, status);
        """,
    ),
    (
        65,
        f"""
        CREATE TABLE customer_requirements (
            {_ID_CODE}
            {columns.CUSTOMER_ID}
            category TEXT NOT NULL,
            requirement TEXT NOT NULL,
            source_document TEXT NOT NULL DEFAULT '',
            implementation TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'identified',
            review_due_on TEXT,
            last_reviewed_on TEXT,
            {_ACTOR});
        CREATE INDEX idx_customer_requirements_customer
            ON customer_requirements (customer_id, status);
        """,
    ),
    (
        66,
        f"""
        CREATE TABLE first_article_inspections (
            {_ID_CODE}
            {columns.PART_NUMBER}
            tooling_id INTEGER REFERENCES tooling(id),
            reason TEXT NOT NULL,
            disposition TEXT NOT NULL DEFAULT 'open',
            disposition_by TEXT NOT NULL DEFAULT '',
            disposition_on TEXT,
            {columns.NOTES_COL}
            {_ACTOR});
        CREATE TABLE fai_dimensions (
            {_ID_CODE}
            fai_id INTEGER NOT NULL REFERENCES first_article_inspections(id),
            characteristic_id INTEGER REFERENCES special_characteristics(id),
            name TEXT NOT NULL,
            nominal_um INTEGER NOT NULL,
            tolerance_um INTEGER NOT NULL,
            measured_um INTEGER,
            {_ACTOR});
        CREATE INDEX idx_fai_dimensions_fai
            ON fai_dimensions (fai_id);
        """,
    ),
    (
        67,
        f"""
        CREATE TABLE eight_d_reports (
            {_ID_CODE}
            title TEXT NOT NULL,
            {_CUSTOMER_CODE_DEFAULT}
            {_PART_NUMBER_DEFAULT}
            {_STATUS_OPEN_COL}
            {columns.OPENED_ON}
            due_on TEXT,
            closed_on TEXT,
            {_ACTOR});
        CREATE TABLE eight_d_disciplines (
            {_ID_CODE}
            report_id INTEGER NOT NULL REFERENCES eight_d_reports(id),
            discipline TEXT NOT NULL,
            {_OWNER_DEFAULT}
            due_on TEXT,
            {_STATUS_PENDING}
            evidence TEXT NOT NULL DEFAULT '',
            completed_on TEXT,
            {_ACTOR},
            UNIQUE (report_id, discipline));
        CREATE INDEX idx_eight_d_disciplines_report
            ON eight_d_disciplines (report_id, status);
        """,
    ),
    (
        68,
        f"""
        CREATE TABLE supplier_claims (
            {_ID_CODE}
            {columns.SUPPLIER_ID}
            category TEXT NOT NULL,
            {columns.DESCRIPTION}
            claimed_cents INTEGER NOT NULL,
            recovered_cents INTEGER,
            {columns.STATUS_DRAFT}
            {columns.OPENED_ON}
            submitted_on TEXT,
            settled_on TEXT,
            {_REFERENCE_DEFAULT}
            {_ACTOR});
        CREATE INDEX idx_supplier_claims_supplier
            ON supplier_claims (supplier_id, status);
        """,
    ),
    (
        69,
        f"""
        CREATE TABLE deviation_requests (
            {_ID_CODE}
            {columns.CUSTOMER_ID}
            {columns.PART_NUMBER}
            {columns.DESCRIPTION}
            reason TEXT NOT NULL DEFAULT '',
            quantity_limit INTEGER NOT NULL,
            quantity_used INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'requested',
            requested_on TEXT NOT NULL,
            decided_on TEXT,
            decided_by TEXT NOT NULL DEFAULT '',
            expires_on TEXT,
            {_ACTOR});
        CREATE INDEX idx_deviation_requests_customer
            ON deviation_requests (customer_id, status);
        """,
    ),
    (
        70,
        f"""
        CREATE TABLE inspection_switching (
            plan_id INTEGER PRIMARY KEY REFERENCES inspection_plans(id),
            severity TEXT NOT NULL DEFAULT 'normal',
            consecutive_accepts INTEGER NOT NULL DEFAULT 0,
            recent_outcomes TEXT NOT NULL DEFAULT '',
            updated_on TEXT NOT NULL,
            {_ACTOR});
        CREATE TABLE switching_outcomes (
            {_ID_CODE}
            plan_id INTEGER NOT NULL REFERENCES inspection_plans(id),
            outcome TEXT NOT NULL,
            severity_before TEXT NOT NULL,
            severity_after TEXT NOT NULL,
            recorded_on TEXT NOT NULL,
            {_ACTOR});
        CREATE INDEX idx_switching_outcomes_plan
            ON switching_outcomes (plan_id, recorded_on);
        """,
    ),
    (
        71,
        f"""
        CREATE TABLE sample_trials (
            {_ID_CODE}
            {columns.CUSTOMER_ID}
            {columns.PART_NUMBER}
            {columns.ALLOY_ID}
            quantity_planned INTEGER NOT NULL,
            quantity_poured INTEGER NOT NULL DEFAULT 0,
            quantity_good INTEGER NOT NULL DEFAULT 0,
            {_STATUS_PLANNED}
            planned_on TEXT NOT NULL,
            poured_on TEXT,
            submitted_on TEXT,
            decided_on TEXT,
            findings TEXT NOT NULL DEFAULT '',
            {_ACTOR});
        CREATE INDEX idx_sample_trials_customer
            ON sample_trials (customer_id, status);
        """,
    ),
    (
        72,
        f"""
        CREATE TABLE tooling_locations (
            {_ID_CODE}
            {_TOOLING_ID_NN}
            location TEXT NOT NULL,
            reason TEXT NOT NULL DEFAULT '',
            moved_on TEXT NOT NULL,
            {_ACTOR});
        CREATE INDEX idx_tooling_locations_tool
            ON tooling_locations (tooling_id, moved_on);
        """,
    ),
    (
        73,
        f"""
        CREATE TABLE melt_treatments (
            {_ID_CODE}
            {columns.HEAT_ID_NN}
            kind TEXT NOT NULL,
            agent TEXT NOT NULL,
            addition_g INTEGER NOT NULL,
            treated_at TEXT NOT NULL,
            fade_minutes INTEGER NOT NULL,
            ladle TEXT NOT NULL DEFAULT '',
            {_ACTOR});
        CREATE INDEX idx_melt_treatments_heat
            ON melt_treatments (heat_id, treated_at);
        """,
    ),
    (
        74,
        f"""
        CREATE TABLE weld_repairs (
            {_ID_CODE}
            {columns.LOT_ID_NN}
            defect TEXT NOT NULL,
            procedure_code TEXT NOT NULL,
            welder TEXT NOT NULL DEFAULT '',
            customer_approved INTEGER NOT NULL DEFAULT 0,
            {_STATUS_PLANNED}
            planned_on TEXT NOT NULL,
            welded_on TEXT,
            inspection_method TEXT NOT NULL DEFAULT '',
            inspection_result TEXT NOT NULL DEFAULT '',
            {_ACTOR});
        CREATE INDEX idx_weld_repairs_lot
            ON weld_repairs (lot_id, status);
        """,
    ),
)

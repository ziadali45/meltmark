"""Append-only schema migrations. Never change a shipped migration's
SQL; add the next number. Shared column fragments below interpolate
into the same byte-identical SQL text. The store checks contiguity
and applies each migration in its own transaction together with its
schema_migrations record. Later migrations live in
migrations_launch.py and continue the sequence."""

from meltmark.migrations_columns import COST_CENTS as _COST_CENTS
from meltmark.migrations_columns import EMPLOYEE_ID_NN as _EMPLOYEE_ID_NN
from meltmark.migrations_columns import LOCATION_DEFAULT as _LOCATION_DEFAULT
from meltmark.migrations_columns import NOTES_COL as _NOTES_COL
from meltmark.migrations_columns import OWNER_DEFAULT as _OWNER_DEFAULT
from meltmark.migrations_columns import QUANTITY as _QUANTITY
from meltmark.migrations_columns import SHIPMENT_ID_NN as _SHIPMENT_ID_NN
from meltmark.migrations_columns import STATUS_ACTIVE as _STATUS_ACTIVE
from meltmark.migrations_columns import STATUS_AVAILABLE as _STATUS_AVAILABLE
from meltmark.migrations_columns import STATUS_DRAFT as _STATUS_DRAFT
from meltmark.migrations_columns import STATUS_OPEN_COL as _STATUS_OPEN_COL
from meltmark.migrations_columns import SUPPLIER_ID as _SUPPLIER_ID
from meltmark.migrations_columns import UNIT_DEFAULT as _UNIT_DEFAULT
from meltmark.migrations_core import (
    ACTOR_CREATED as _ACTOR_CREATED,
)
from meltmark.migrations_core import (
    CORE_MIGRATIONS,
)
from meltmark.migrations_core import (
    ID_CODE as _ID_CODE,
)
from meltmark.migrations_depth import DEPTH_MIGRATIONS
from meltmark.migrations_growth import GROWTH_MIGRATIONS
from meltmark.migrations_growth_mid import GROWTH_MID_MIGRATIONS
from meltmark.migrations_growth_tail import GROWTH_TAIL_MIGRATIONS
from meltmark.migrations_launch import LAUNCH_MIGRATIONS
from meltmark.migrations_launch_tail import LAUNCH_TAIL_MIGRATIONS
from meltmark.migrations_ops import OPS_MIGRATIONS
from meltmark.migrations_plant import PLANT_MIGRATIONS
from meltmark.migrations_plant_mid import PLANT_MID_MIGRATIONS
from meltmark.migrations_plant_tail import PLANT_TAIL_MIGRATIONS
from meltmark.migrations_shop import SHOP_MIGRATIONS

MIGRATIONS: tuple[tuple[int, str], ...] = (
    *CORE_MIGRATIONS,
    *OPS_MIGRATIONS,
    *SHOP_MIGRATIONS,
    (
        30,
        f"""
        CREATE TABLE warehouse_bins (
            {_ID_CODE}
            zone TEXT NOT NULL DEFAULT '', aisle TEXT NOT NULL DEFAULT '',
            level INTEGER NOT NULL DEFAULT 0,
            capacity_units INTEGER NOT NULL,
            {_STATUS_ACTIVE}
            {_ACTOR_CREATED});
        CREATE TABLE finished_stock (
            {_ID_CODE}
            lot_id INTEGER REFERENCES lots(id),
            part_number TEXT NOT NULL, revision TEXT NOT NULL DEFAULT '',
            bin_id INTEGER NOT NULL REFERENCES warehouse_bins(id),
            {_QUANTITY}
            unit_cost_cents INTEGER NOT NULL DEFAULT 0,
            {_STATUS_AVAILABLE}
            received_on TEXT NOT NULL,
            {_ACTOR_CREATED});
        CREATE TABLE stock_movements (
            {_ID_CODE}
            stock_id INTEGER NOT NULL REFERENCES finished_stock(id),
            kind TEXT NOT NULL, quantity INTEGER NOT NULL,
            from_bin TEXT NOT NULL DEFAULT '', to_bin TEXT NOT NULL DEFAULT '',
            shipment_code TEXT NOT NULL DEFAULT '',
            {_NOTES_COL}
            {_ACTOR_CREATED});
        CREATE TABLE dispatch_staging (
            {_ID_CODE}
            {_SHIPMENT_ID_NN}
            stock_id INTEGER NOT NULL REFERENCES finished_stock(id),
            {_QUANTITY}
            status TEXT NOT NULL DEFAULT 'staged',
            staged_on TEXT NOT NULL, dispatched_at TEXT,
            {_ACTOR_CREATED});
        CREATE INDEX idx_stock_bin ON finished_stock (bin_id, status);
        CREATE INDEX idx_stock_part ON finished_stock (part_number, revision);
        CREATE INDEX idx_movements_stock ON stock_movements (stock_id, created_at);
        CREATE INDEX idx_staging_shipment ON dispatch_staging (shipment_id, status);
        """,
    ),
    (
        31,
        f"""
        CREATE TABLE instruments (
            {_ID_CODE}
            name TEXT NOT NULL, kind TEXT NOT NULL,
            serial TEXT NOT NULL DEFAULT '',
            {_LOCATION_DEFAULT}
            {_UNIT_DEFAULT}
            tolerance_milli INTEGER NOT NULL,
            interval_days INTEGER NOT NULL,
            {_STATUS_ACTIVE}
            last_calibrated_on TEXT, next_due_on TEXT,
            {_ACTOR_CREATED});
        CREATE TABLE calibrations (
            {_ID_CODE}
            instrument_id INTEGER NOT NULL REFERENCES instruments(id),
            calibrated_on TEXT NOT NULL, due_on TEXT NOT NULL,
            reference_milli INTEGER NOT NULL,
            as_found_milli INTEGER NOT NULL,
            as_left_milli INTEGER NOT NULL,
            verdict TEXT NOT NULL,
            provider TEXT NOT NULL DEFAULT '',
            certificate TEXT NOT NULL DEFAULT '',
            {_NOTES_COL}
            {_ACTOR_CREATED});
        CREATE INDEX idx_instruments_due ON instruments (status, next_due_on);
        CREATE INDEX idx_calibrations_instrument
            ON calibrations (instrument_id, calibrated_on);
        """,
    ),
    (
        32,
        f"""
        CREATE TABLE supplier_audits (
            {_ID_CODE}
            {_SUPPLIER_ID}
            audited_on TEXT NOT NULL, auditor TEXT NOT NULL DEFAULT '',
            score_bp INTEGER NOT NULL, result TEXT NOT NULL,
            findings TEXT NOT NULL DEFAULT '', next_due_on TEXT,
            {_ACTOR_CREATED});
        CREATE TABLE supplier_approvals (
            {_ID_CODE}
            {_SUPPLIER_ID}
            scope TEXT NOT NULL DEFAULT 'all',
            status TEXT NOT NULL DEFAULT 'approved',
            approved_on TEXT NOT NULL, expires_on TEXT,
            approved_by TEXT NOT NULL DEFAULT '',
            reason TEXT NOT NULL DEFAULT '',
            {_ACTOR_CREATED});
        CREATE TABLE supplier_corrective_actions (
            {_ID_CODE}
            {_SUPPLIER_ID}
            title TEXT NOT NULL, issue TEXT NOT NULL,
            {_STATUS_OPEN_COL}
            opened_on TEXT NOT NULL, due_on TEXT,
            {_OWNER_DEFAULT}
            containment TEXT NOT NULL DEFAULT '',
            root_cause TEXT NOT NULL DEFAULT '',
            action TEXT NOT NULL DEFAULT '',
            verification TEXT NOT NULL DEFAULT '',
            closed_on TEXT, {_ACTOR_CREATED});
        CREATE INDEX idx_supplier_audits_supplier
            ON supplier_audits (supplier_id, audited_on);
        CREATE INDEX idx_supplier_approvals_supplier
            ON supplier_approvals (supplier_id, status);
        CREATE INDEX idx_corrective_supplier
            ON supplier_corrective_actions (supplier_id, status);
        """,
    ),
    (
        33,
        f"""
        CREATE TABLE training_courses (
            {_ID_CODE}
            title TEXT NOT NULL, skill TEXT NOT NULL,
            validity_days INTEGER NOT NULL,
            provider TEXT NOT NULL DEFAULT '',
            {_STATUS_ACTIVE}
            {_ACTOR_CREATED});
        CREATE TABLE training_records (
            {_ID_CODE}
            {_EMPLOYEE_ID_NN}
            course_id INTEGER NOT NULL REFERENCES training_courses(id),
            completed_on TEXT NOT NULL, expires_on TEXT,
            result TEXT NOT NULL DEFAULT 'pass',
            score_bp INTEGER, trainer TEXT NOT NULL DEFAULT '',
            {_ACTOR_CREATED});
        CREATE TABLE competency_requirements (
            {_ID_CODE}
            operation TEXT NOT NULL,
            course_id INTEGER NOT NULL REFERENCES training_courses(id),
            {_STATUS_ACTIVE}
            {_ACTOR_CREATED},
            UNIQUE (operation, course_id));
        CREATE INDEX idx_training_records_employee
            ON training_records (employee_id, expires_on);
        CREATE INDEX idx_training_records_course
            ON training_records (course_id, completed_on);
        CREATE INDEX idx_competency_operation
            ON competency_requirements (operation, status);
        """,
    ),
    (
        34,
        f"""
        CREATE TABLE controlled_documents (
            {_ID_CODE}
            document_number TEXT NOT NULL, revision TEXT NOT NULL,
            title TEXT NOT NULL, kind TEXT NOT NULL,
            {_STATUS_DRAFT}
            {_OWNER_DEFAULT}
            effective_from TEXT, review_due_on TEXT,
            {_ACTOR_CREATED},
            UNIQUE (document_number, revision));
        CREATE TABLE document_approvals (
            {_ID_CODE}
            document_id INTEGER NOT NULL REFERENCES controlled_documents(id),
            approver TEXT NOT NULL, decision TEXT NOT NULL,
            decided_on TEXT NOT NULL, notes TEXT NOT NULL DEFAULT '',
            {_ACTOR_CREATED});
        CREATE TABLE document_links (
            {_ID_CODE}
            document_id INTEGER NOT NULL REFERENCES controlled_documents(id),
            link_kind TEXT NOT NULL, link_ref TEXT NOT NULL,
            {_ACTOR_CREATED},
            UNIQUE (document_id, link_kind, link_ref));
        CREATE TABLE document_usage (
            {_ID_CODE}
            document_id INTEGER NOT NULL REFERENCES controlled_documents(id),
            used_by TEXT NOT NULL, used_on TEXT NOT NULL,
            context TEXT NOT NULL DEFAULT '',
            {_ACTOR_CREATED});
        CREATE INDEX idx_documents_number
            ON controlled_documents (document_number, status);
        CREATE INDEX idx_document_links_ref
            ON document_links (link_kind, link_ref);
        CREATE INDEX idx_document_usage_document
            ON document_usage (document_id, used_on);
        """,
    ),
    (
        35,
        f"""
        CREATE TABLE waste_records (
            {_ID_CODE}
            stream TEXT NOT NULL, quantity_g INTEGER NOT NULL,
            disposal_method TEXT NOT NULL,
            disposal_cost_cents INTEGER NOT NULL DEFAULT 0,
            contractor TEXT NOT NULL DEFAULT '',
            manifest_ref TEXT NOT NULL DEFAULT '',
            recorded_on TEXT NOT NULL,
            {_ACTOR_CREATED});
        CREATE TABLE utility_readings (
            {_ID_CODE}
            utility TEXT NOT NULL, quantity_milli INTEGER NOT NULL,
            unit TEXT NOT NULL, period_start TEXT NOT NULL,
            period_end TEXT NOT NULL,
            {_COST_CENTS}
            meter TEXT NOT NULL DEFAULT '',
            {_ACTOR_CREATED});
        CREATE TABLE environmental_targets (
            {_ID_CODE}
            metric TEXT NOT NULL, limit_milli INTEGER NOT NULL,
            {_UNIT_DEFAULT}
            period TEXT NOT NULL DEFAULT 'monthly',
            {_ACTOR_CREATED},
            UNIQUE (metric, period));
        CREATE INDEX idx_waste_records_stream
            ON waste_records (stream, recorded_on);
        CREATE INDEX idx_utility_readings_period
            ON utility_readings (utility, period_start, period_end);
        """,
    ),
    (
        36,
        f"""
        CREATE TABLE recall_drills (
            {_ID_CODE}
            scope_kind TEXT NOT NULL, scope_ref TEXT NOT NULL,
            {_STATUS_OPEN_COL}
            started_at TEXT NOT NULL, completed_at TEXT,
            affected_customers INTEGER NOT NULL DEFAULT 0,
            quantity_shipped INTEGER NOT NULL DEFAULT 0,
            quantity_stocked INTEGER NOT NULL DEFAULT 0,
            quantity_unaccounted INTEGER NOT NULL DEFAULT 0,
            findings TEXT NOT NULL DEFAULT '',
            {_ACTOR_CREATED});
        CREATE INDEX idx_recall_drills_scope
            ON recall_drills (scope_kind, scope_ref);
        """,
    ),
    (
        37,
        f"""
        CREATE TABLE fmea_studies (
            {_ID_CODE}
            part_number TEXT NOT NULL, revision TEXT NOT NULL DEFAULT '',
            title TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'draft',
            owner TEXT NOT NULL DEFAULT '', approved_by TEXT NOT NULL DEFAULT '',
            approved_on TEXT, {_ACTOR_CREATED});
        CREATE TABLE fmea_items (
            {_ID_CODE}
            study_id INTEGER NOT NULL REFERENCES fmea_studies(id),
            process_step TEXT NOT NULL, failure_mode TEXT NOT NULL,
            effect TEXT NOT NULL, cause TEXT NOT NULL,
            prevention_control TEXT NOT NULL DEFAULT '',
            detection_control TEXT NOT NULL DEFAULT '',
            severity INTEGER NOT NULL, occurrence INTEGER NOT NULL,
            detection INTEGER NOT NULL,
            recommended_action TEXT NOT NULL DEFAULT '',
            action_owner TEXT NOT NULL DEFAULT '', action_due_on TEXT,
            action_status TEXT NOT NULL DEFAULT 'open',
            revised_severity INTEGER, revised_occurrence INTEGER,
            revised_detection INTEGER, {_ACTOR_CREATED});
        CREATE TABLE control_plans (
            {_ID_CODE} part_number TEXT NOT NULL,
            revision TEXT NOT NULL DEFAULT '', title TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'draft', owner TEXT NOT NULL DEFAULT '',
            approved_by TEXT NOT NULL DEFAULT '', approved_on TEXT,
            {_ACTOR_CREATED});
        CREATE TABLE control_plan_lines (
            {_ID_CODE}
            plan_id INTEGER NOT NULL REFERENCES control_plans(id),
            process_step TEXT NOT NULL, characteristic TEXT NOT NULL,
            specification TEXT NOT NULL, method TEXT NOT NULL,
            sample_size INTEGER NOT NULL DEFAULT 1,
            frequency TEXT NOT NULL DEFAULT '',
            reaction_plan TEXT NOT NULL DEFAULT 'stop_and_contain',
            fmea_item_id INTEGER REFERENCES fmea_items(id),
            {_ACTOR_CREATED});
        CREATE INDEX idx_fmea_items_study ON fmea_items (study_id, severity);
        CREATE INDEX idx_control_lines_plan ON control_plan_lines (plan_id);
        """,
    ),
    (
        38,
        f"""
        CREATE TABLE pack_specs (
            {_ID_CODE} part_number TEXT NOT NULL,
            customer_code TEXT NOT NULL DEFAULT '', kind TEXT NOT NULL,
            units_per_pack INTEGER NOT NULL, tare_g INTEGER NOT NULL DEFAULT 0,
            max_gross_g INTEGER NOT NULL DEFAULT 0, label_template TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'active', actor TEXT NOT NULL,
            created_at TEXT NOT NULL);
        CREATE TABLE packed_units (
            {_ID_CODE} spec_id INTEGER NOT NULL
                REFERENCES pack_specs(id), lot_id INTEGER REFERENCES lots(id),
            quantity INTEGER NOT NULL, gross_g INTEGER NOT NULL DEFAULT 0,
            label_serial TEXT NOT NULL UNIQUE, status TEXT NOT NULL DEFAULT 'open',
            packed_on TEXT NOT NULL, shipment_code TEXT NOT NULL DEFAULT '',
            {_ACTOR_CREATED});
        CREATE TABLE label_checks (
            {_ID_CODE} packed_unit_id INTEGER
                NOT NULL REFERENCES packed_units(id), result TEXT NOT NULL,
            scanned_serial TEXT NOT NULL DEFAULT '', checked_by TEXT NOT NULL DEFAULT '',
            checked_on TEXT NOT NULL, notes TEXT NOT NULL DEFAULT '',
            {_ACTOR_CREATED}
        );
        CREATE INDEX idx_packed_units_lot ON packed_units (lot_id, status);
        CREATE INDEX idx_label_checks_unit ON label_checks (packed_unit_id, result);
        """,
    ),
    (
        39,
        f"""
        CREATE TABLE internal_audits (
            {_ID_CODE} area TEXT NOT NULL,
            title TEXT NOT NULL, auditor TEXT NOT NULL, auditee TEXT NOT NULL DEFAULT '',
            scheduled_on TEXT NOT NULL, completed_on TEXT,
            status TEXT NOT NULL DEFAULT 'scheduled', scope TEXT NOT NULL DEFAULT '',
            {_ACTOR_CREATED});
        CREATE TABLE audit_findings (
            {_ID_CODE}
            audit_id INTEGER NOT NULL REFERENCES internal_audits(id),
            grade TEXT NOT NULL, clause TEXT NOT NULL DEFAULT '',
            description TEXT NOT NULL, evidence TEXT NOT NULL DEFAULT '',
            action TEXT NOT NULL DEFAULT '', owner TEXT NOT NULL DEFAULT '',
            due_on TEXT, status TEXT NOT NULL DEFAULT 'open',
            verified_by TEXT NOT NULL DEFAULT '', verified_on TEXT,
            {_ACTOR_CREATED});
        CREATE INDEX idx_internal_audits_area ON internal_audits (area, scheduled_on);
        CREATE INDEX idx_audit_findings_audit ON audit_findings (audit_id, status);
        """,
    ),
    (
        40,
        f"""
        CREATE TABLE msa_studies (
            {_ID_CODE}
            instrument_code TEXT NOT NULL, characteristic TEXT NOT NULL,
            kind TEXT NOT NULL DEFAULT 'gage_rr',
            tolerance_milli INTEGER NOT NULL, unit TEXT NOT NULL DEFAULT '',
            studied_on TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'open',
            verdict TEXT, grr_bp INTEGER,
            {_ACTOR_CREATED});
        CREATE TABLE msa_readings (
            {_ID_CODE}
            study_id INTEGER NOT NULL REFERENCES msa_studies(id),
            part_ref TEXT NOT NULL, operator TEXT NOT NULL,
            trial INTEGER NOT NULL, reading_milli INTEGER NOT NULL,
            {_ACTOR_CREATED});
        CREATE INDEX idx_msa_readings_study ON msa_readings (study_id, part_ref);
        """,
    ),
    (
        41,
        f"""
        CREATE TABLE ppap_submissions (
            {_ID_CODE}
            part_number TEXT NOT NULL, revision TEXT NOT NULL DEFAULT '',
            customer_code TEXT NOT NULL, level INTEGER NOT NULL DEFAULT 3,
            reason TEXT NOT NULL DEFAULT '', submitted_on TEXT,
            disposition TEXT NOT NULL DEFAULT 'draft',
            disposition_by TEXT NOT NULL DEFAULT '', disposition_on TEXT,
            interim_until TEXT, notes TEXT NOT NULL DEFAULT '',
            {_ACTOR_CREATED});
        CREATE TABLE ppap_elements (
            {_ID_CODE}
            submission_id INTEGER NOT NULL REFERENCES ppap_submissions(id),
            element TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'pending',
            reference TEXT NOT NULL DEFAULT '', notes TEXT NOT NULL DEFAULT '',
            {_ACTOR_CREATED});
        CREATE INDEX idx_ppap_elements_sub ON ppap_elements (submission_id, element);
        CREATE INDEX idx_ppap_part ON ppap_submissions (part_number, customer_code);
        """,
    ),
    (
        42,
        f"""
        CREATE TABLE customer_complaints (
            {_ID_CODE}
            customer_code TEXT NOT NULL, part_number TEXT NOT NULL DEFAULT '',
            lot_code TEXT NOT NULL DEFAULT '', source TEXT NOT NULL,
            severity TEXT NOT NULL, title TEXT NOT NULL,
            description TEXT NOT NULL DEFAULT '', quantity INTEGER NOT NULL DEFAULT 0,
            received_on TEXT NOT NULL, response_due_on TEXT,
            status TEXT NOT NULL DEFAULT 'open', owner TEXT NOT NULL DEFAULT '',
            containment TEXT NOT NULL DEFAULT '', root_cause TEXT NOT NULL DEFAULT '',
            corrective_action TEXT NOT NULL DEFAULT '',
            verification TEXT NOT NULL DEFAULT '', closed_on TEXT,
            {_ACTOR_CREATED});
        CREATE INDEX idx_complaints_customer
            ON customer_complaints (customer_code, status);
        """,
    ),
    (
        43,
        f"""
        CREATE TABLE lpa_checks (
            {_ID_CODE}
            layer TEXT NOT NULL, area TEXT NOT NULL, auditor TEXT NOT NULL,
            checked_on TEXT NOT NULL, actor TEXT NOT NULL,
            created_at TEXT NOT NULL);
        CREATE TABLE lpa_items (
            {_ID_CODE}
            check_id INTEGER NOT NULL REFERENCES lpa_checks(id),
            question TEXT NOT NULL, result TEXT NOT NULL,
            correction TEXT NOT NULL DEFAULT '',
            {_ACTOR_CREATED});
        CREATE INDEX idx_lpa_items_check ON lpa_items (check_id, result);
        """,
    ),
    *LAUNCH_MIGRATIONS,
    *LAUNCH_TAIL_MIGRATIONS,
    *DEPTH_MIGRATIONS,
    *GROWTH_MIGRATIONS,
    *GROWTH_MID_MIGRATIONS,
    *GROWTH_TAIL_MIGRATIONS,
    *PLANT_MIGRATIONS,
    *PLANT_MID_MIGRATIONS,
    *PLANT_TAIL_MIGRATIONS,
)

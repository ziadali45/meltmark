"""Append-only schema migrations for the launch and operations
modules, split from migrations.py so neither file grows without
bound. Numbers continue the single sequence in migrations.py; never
edit a shipped migration, add the next number here."""

LAUNCH_MIGRATIONS: tuple[tuple[int, str], ...] = (
    (
        50,
        """
        CREATE TABLE customer_scorecards (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            customer_id INTEGER NOT NULL REFERENCES customers(id),
            period TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'draft',
            published_on TEXT,
            actor TEXT NOT NULL, created_at TEXT NOT NULL,
            UNIQUE (customer_id, period));
        CREATE TABLE scorecard_metrics (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            scorecard_id INTEGER NOT NULL REFERENCES customer_scorecards(id),
            metric_kind TEXT NOT NULL, score_bp INTEGER NOT NULL,
            weight_bp INTEGER NOT NULL, note TEXT NOT NULL DEFAULT '',
            actor TEXT NOT NULL, created_at TEXT NOT NULL,
            UNIQUE (scorecard_id, metric_kind));
        CREATE TABLE scorecard_actions (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            scorecard_id INTEGER NOT NULL REFERENCES customer_scorecards(id),
            description TEXT NOT NULL, owner TEXT NOT NULL DEFAULT '',
            due_on TEXT, status TEXT NOT NULL DEFAULT 'open',
            evidence TEXT NOT NULL DEFAULT '',
            actor TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE INDEX idx_scorecards_customer ON customer_scorecards (customer_id, period);
        CREATE INDEX idx_scorecard_metrics_card ON scorecard_metrics (scorecard_id);
        CREATE INDEX idx_scorecard_actions_card ON scorecard_actions (scorecard_id, status);
        """,
    ),
    (
        51,
        """
        CREATE TABLE warranty_claims (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            customer_id INTEGER NOT NULL REFERENCES customers(id),
            part_number TEXT NOT NULL, failure_mode TEXT NOT NULL,
            quantity_claimed INTEGER NOT NULL,
            quantity_confirmed INTEGER NOT NULL DEFAULT 0,
            claim_cost_cents INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'open',
            heat_code TEXT NOT NULL DEFAULT '',
            reported_on TEXT NOT NULL, closed_on TEXT,
            resolution TEXT NOT NULL DEFAULT '',
            actor TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE INDEX idx_warranty_customer ON warranty_claims (customer_id, status);
        CREATE INDEX idx_warranty_part ON warranty_claims (part_number, failure_mode);
        CREATE INDEX idx_warranty_reported ON warranty_claims (reported_on);
        """,
    ),
    (
        52,
        """
        CREATE TABLE containment_plans (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            customer_id INTEGER NOT NULL REFERENCES customers(id),
            part_number TEXT NOT NULL, reason TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'active',
            started_on TEXT NOT NULL, review_on TEXT,
            exit_quantity INTEGER NOT NULL,
            exit_defect_bp INTEGER NOT NULL DEFAULT 0,
            exited_on TEXT, extension_reason TEXT NOT NULL DEFAULT '',
            actor TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE TABLE containment_inspections (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            plan_id INTEGER NOT NULL REFERENCES containment_plans(id),
            inspected_on TEXT NOT NULL,
            quantity_inspected INTEGER NOT NULL,
            defects_found INTEGER NOT NULL DEFAULT 0,
            escapes INTEGER NOT NULL DEFAULT 0,
            inspector TEXT NOT NULL DEFAULT '',
            actor TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE INDEX idx_containment_customer ON containment_plans (customer_id, status);
        CREATE INDEX idx_containment_insp_plan ON containment_inspections (plan_id);
        """,
    ),
    (
        53,
        """
        CREATE TABLE shift_records (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            asset_code TEXT NOT NULL, shift_on TEXT NOT NULL,
            planned_minutes INTEGER NOT NULL,
            ideal_cycle_seconds INTEGER NOT NULL,
            total_count INTEGER NOT NULL DEFAULT 0,
            good_count INTEGER NOT NULL DEFAULT 0,
            actor TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE TABLE downtime_events (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            asset_code TEXT NOT NULL, category TEXT NOT NULL,
            reason TEXT NOT NULL, started_at TEXT NOT NULL,
            ended_at TEXT, minutes INTEGER NOT NULL DEFAULT 0,
            note TEXT NOT NULL DEFAULT '',
            actor TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE INDEX idx_shift_asset ON shift_records (asset_code, shift_on);
        CREATE INDEX idx_downtime_asset ON downtime_events (asset_code, started_at);
        """,
    ),
    (
        54,
        """
        CREATE TABLE lpa_schedules (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            layer TEXT NOT NULL, area TEXT NOT NULL,
            frequency_days INTEGER NOT NULL,
            auditor_role TEXT NOT NULL DEFAULT '',
            next_due_on TEXT NOT NULL,
            last_completed_on TEXT,
            active INTEGER NOT NULL DEFAULT 1,
            actor TEXT NOT NULL, created_at TEXT NOT NULL,
            UNIQUE (layer, area));
        CREATE TABLE lpa_questions (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            layer TEXT NOT NULL, area TEXT NOT NULL DEFAULT '',
            question TEXT NOT NULL,
            active INTEGER NOT NULL DEFAULT 1,
            actor TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE TABLE lpa_completions (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            schedule_id INTEGER NOT NULL REFERENCES lpa_schedules(id),
            check_code TEXT NOT NULL DEFAULT '',
            completed_on TEXT NOT NULL, due_on TEXT NOT NULL,
            on_time INTEGER NOT NULL DEFAULT 1,
            actor TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE INDEX idx_lpa_sched_due ON lpa_schedules (active, next_due_on);
        CREATE INDEX idx_lpa_questions_layer ON lpa_questions (layer, area, active);
        CREATE INDEX idx_lpa_completions_sched ON lpa_completions (schedule_id);
        """,
    ),
    (
        55,
        """
        CREATE TABLE ht_qualifications (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            asset_code TEXT NOT NULL, cycle_type TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'qualified',
            qualified_on TEXT NOT NULL, expires_on TEXT NOT NULL,
            setpoint_c INTEGER NOT NULL,
            tolerance_c INTEGER NOT NULL,
            actor TEXT NOT NULL, created_at TEXT NOT NULL,
            UNIQUE (asset_code, cycle_type));
        CREATE TABLE ht_surveys (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,
            qualification_id INTEGER NOT NULL REFERENCES ht_qualifications(id),
            survey_kind TEXT NOT NULL, surveyed_on TEXT NOT NULL,
            setpoint_c INTEGER NOT NULL,
            measured_min_c INTEGER NOT NULL,
            measured_max_c INTEGER NOT NULL,
            result TEXT NOT NULL,
            surveyor TEXT NOT NULL DEFAULT '',
            actor TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE INDEX idx_ht_qual_asset ON ht_qualifications (asset_code, status);
        CREATE INDEX idx_ht_surveys_qual ON ht_surveys (qualification_id, surveyed_on);
        """,
    ),
)

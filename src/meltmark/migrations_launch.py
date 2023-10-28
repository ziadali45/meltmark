"""Append-only schema migrations for the launch and operations
modules, split from migrations.py so neither file grows without
bound. Numbers continue the single sequence in migrations.py; never
edit a shipped migration, add the next number here."""

LAUNCH_MIGRATIONS: tuple[tuple[int, str], ...] = (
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

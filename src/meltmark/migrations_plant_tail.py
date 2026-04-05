"""Append-only schema migrations continuing the plant
sequence. Never edit a shipped migration."""

PLANT_TAIL_MIGRATIONS: tuple[tuple[int, str], ...] = (
    (
        130,
        """
        CREATE TABLE extinguishers (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            location TEXT NOT NULL,
            kind TEXT NOT NULL,
            nominal_weight_g INTEGER NOT NULL,
            manufactured_on TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'in_service',
            notes TEXT NOT NULL DEFAULT '',
            actor TEXT,
            created_at TEXT NOT NULL
        );
        CREATE TABLE extinguisher_checks (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            extinguisher_id INTEGER NOT NULL REFERENCES extinguishers (id),
            weight_g INTEGER NOT NULL,
            pressure_ok INTEGER NOT NULL,
            pin_sealed INTEGER NOT NULL,
            verdict TEXT NOT NULL,
            checked_on TEXT NOT NULL,
            notes TEXT NOT NULL DEFAULT '',
            actor TEXT,
            created_at TEXT NOT NULL
        );
        CREATE TABLE extinguisher_services (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            extinguisher_id INTEGER NOT NULL REFERENCES extinguishers (id),
            service_kind TEXT NOT NULL,
            cost_cents INTEGER NOT NULL DEFAULT 0,
            serviced_on TEXT NOT NULL,
            notes TEXT NOT NULL DEFAULT '',
            actor TEXT,
            created_at TEXT NOT NULL
        );
        CREATE INDEX idx_extinguisher_checks_unit
            ON extinguisher_checks (extinguisher_id, checked_on);
        CREATE INDEX idx_extinguisher_services_unit
            ON extinguisher_services (extinguisher_id, serviced_on);
        """,
    ),
    (
        131,
        """
        CREATE TABLE steam_traps (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            location TEXT NOT NULL,
            kind TEXT NOT NULL,
            orifice_mm INTEGER NOT NULL,
            pressure_kpa INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'in_service',
            notes TEXT NOT NULL DEFAULT '',
            actor TEXT,
            created_at TEXT NOT NULL
        );
        CREATE TABLE trap_surveys (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            trap_id INTEGER NOT NULL REFERENCES steam_traps (id),
            condition TEXT NOT NULL,
            steam_loss_milli_kg_h INTEGER NOT NULL DEFAULT 0,
            surveyed_on TEXT NOT NULL,
            notes TEXT NOT NULL DEFAULT '',
            actor TEXT,
            created_at TEXT NOT NULL
        );
        CREATE TABLE trap_repairs (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            trap_id INTEGER NOT NULL REFERENCES steam_traps (id),
            cost_cents INTEGER NOT NULL DEFAULT 0,
            repaired_on TEXT NOT NULL,
            notes TEXT NOT NULL DEFAULT '',
            actor TEXT,
            created_at TEXT NOT NULL
        );
        CREATE INDEX idx_trap_surveys_trap
            ON trap_surveys (trap_id, surveyed_on);
        CREATE INDEX idx_trap_repairs_trap
            ON trap_repairs (trap_id, repaired_on);
        """,
    ),
    (
        132,
        """
        CREATE TABLE pressure_vessels (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            location TEXT NOT NULL,
            kind TEXT NOT NULL,
            design_pressure_kpa INTEGER NOT NULL,
            nominal_thickness_milli_mm INTEGER NOT NULL,
            minimum_thickness_milli_mm INTEGER NOT NULL,
            commissioned_on TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'in_service',
            notes TEXT NOT NULL DEFAULT '',
            actor TEXT,
            created_at TEXT NOT NULL
        );
        CREATE TABLE vessel_readings (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            vessel_id INTEGER NOT NULL REFERENCES pressure_vessels (id),
            point TEXT NOT NULL DEFAULT '',
            thickness_milli_mm INTEGER NOT NULL,
            measured_on TEXT NOT NULL,
            notes TEXT NOT NULL DEFAULT '',
            actor TEXT,
            created_at TEXT NOT NULL
        );
        CREATE TABLE vessel_examinations (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            vessel_id INTEGER NOT NULL REFERENCES pressure_vessels (id),
            examination_kind TEXT NOT NULL,
            result TEXT NOT NULL,
            cost_cents INTEGER NOT NULL DEFAULT 0,
            examined_on TEXT NOT NULL,
            notes TEXT NOT NULL DEFAULT '',
            actor TEXT,
            created_at TEXT NOT NULL
        );
        CREATE INDEX idx_vessel_readings_vessel
            ON vessel_readings (vessel_id, measured_on);
        CREATE INDEX idx_vessel_examinations_vessel
            ON vessel_examinations (vessel_id, examined_on);
        """,
    ),
    (
        133,
        """
        CREATE TABLE thermography_surveys (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            asset_code TEXT NOT NULL,
            asset_kind TEXT NOT NULL,
            ambient_tenth_c INTEGER NOT NULL,
            surveyed_on TEXT NOT NULL,
            notes TEXT NOT NULL DEFAULT '',
            actor TEXT,
            created_at TEXT NOT NULL
        );
        CREATE TABLE thermography_hotspots (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            survey_id INTEGER NOT NULL REFERENCES thermography_surveys (id),
            point TEXT NOT NULL,
            temperature_tenth_c INTEGER NOT NULL,
            reference_tenth_c INTEGER NOT NULL,
            load_bp INTEGER NOT NULL DEFAULT 10000,
            severity TEXT NOT NULL,
            resolved_on TEXT,
            notes TEXT NOT NULL DEFAULT '',
            actor TEXT,
            created_at TEXT NOT NULL
        );
        CREATE INDEX idx_thermography_surveys_asset
            ON thermography_surveys (asset_code, surveyed_on);
        CREATE INDEX idx_thermography_hotspots_survey
            ON thermography_hotspots (survey_id, severity);
        """,
    ),
    (
        134,
        """
        CREATE TABLE saw_blades (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            kind TEXT NOT NULL,
            diameter_mm INTEGER NOT NULL,
            teeth INTEGER NOT NULL DEFAULT 0,
            rated_cuts INTEGER NOT NULL,
            cost_cents INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'spare',
            notes TEXT NOT NULL DEFAULT '',
            actor TEXT,
            created_at TEXT NOT NULL
        );
        CREATE TABLE blade_cuts (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            blade_id INTEGER NOT NULL REFERENCES saw_blades (id),
            part_code TEXT NOT NULL,
            cuts INTEGER NOT NULL,
            material TEXT NOT NULL DEFAULT '',
            cut_on TEXT NOT NULL,
            notes TEXT NOT NULL DEFAULT '',
            actor TEXT,
            created_at TEXT NOT NULL
        );
        CREATE TABLE blade_events (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            blade_id INTEGER NOT NULL REFERENCES saw_blades (id),
            event TEXT NOT NULL,
            cost_cents INTEGER NOT NULL DEFAULT 0,
            event_on TEXT NOT NULL,
            notes TEXT NOT NULL DEFAULT '',
            actor TEXT,
            created_at TEXT NOT NULL
        );
        CREATE INDEX idx_blade_cuts_blade ON blade_cuts (blade_id, cut_on);
        CREATE INDEX idx_blade_events_blade ON blade_events (blade_id, event_on);
        """,
    ),
    (
        135,
        """
        CREATE TABLE moulding_flasks (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            material TEXT NOT NULL,
            length_mm INTEGER NOT NULL,
            width_mm INTEGER NOT NULL,
            depth_mm INTEGER NOT NULL,
            rated_uses INTEGER NOT NULL,
            cost_cents INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'spare',
            notes TEXT NOT NULL DEFAULT '',
            actor TEXT,
            created_at TEXT NOT NULL
        );
        CREATE TABLE flask_uses (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            flask_id INTEGER NOT NULL REFERENCES moulding_flasks (id),
            mould_code TEXT NOT NULL,
            uses INTEGER NOT NULL,
            used_on TEXT NOT NULL,
            notes TEXT NOT NULL DEFAULT '',
            actor TEXT,
            created_at TEXT NOT NULL
        );
        CREATE TABLE flask_events (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            flask_id INTEGER NOT NULL REFERENCES moulding_flasks (id),
            event TEXT NOT NULL,
            cost_cents INTEGER NOT NULL DEFAULT 0,
            event_on TEXT NOT NULL,
            notes TEXT NOT NULL DEFAULT '',
            actor TEXT,
            created_at TEXT NOT NULL
        );
        CREATE INDEX idx_flask_uses_flask ON flask_uses (flask_id, used_on);
        CREATE INDEX idx_flask_events_flask ON flask_events (flask_id, event_on);
        """,
    ),
    (
        136,
        """
        CREATE TABLE ceramic_filters (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            material TEXT NOT NULL,
            pore_ppi INTEGER NOT NULL,
            size_mm INTEGER NOT NULL,
            batch TEXT NOT NULL DEFAULT '',
            cost_cents INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'in_stock',
            notes TEXT NOT NULL DEFAULT '',
            actor TEXT,
            created_at TEXT NOT NULL
        );
        CREATE TABLE filter_uses (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            filter_id INTEGER NOT NULL REFERENCES ceramic_filters (id),
            heat_code TEXT NOT NULL,
            metal_kg INTEGER NOT NULL,
            verdict TEXT NOT NULL,
            used_on TEXT NOT NULL,
            notes TEXT NOT NULL DEFAULT '',
            actor TEXT,
            created_at TEXT NOT NULL
        );
        CREATE INDEX idx_filter_uses_filter ON filter_uses (filter_id, used_on);
        CREATE INDEX idx_ceramic_filters_status ON ceramic_filters (status, material);
        """,
    ),
    (
        137,
        """
        CREATE TABLE ppe_items (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            kind TEXT NOT NULL,
            size TEXT NOT NULL DEFAULT '',
            replacement_days INTEGER NOT NULL,
            cost_cents INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'in_stock',
            notes TEXT NOT NULL DEFAULT '',
            actor TEXT,
            created_at TEXT NOT NULL
        );
        CREATE TABLE ppe_issues (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            item_id INTEGER NOT NULL REFERENCES ppe_items (id),
            employee_code TEXT NOT NULL,
            issued_on TEXT NOT NULL,
            returned_on TEXT,
            condition TEXT NOT NULL DEFAULT 'good',
            notes TEXT NOT NULL DEFAULT '',
            actor TEXT,
            created_at TEXT NOT NULL
        );
        CREATE INDEX idx_ppe_issues_item ON ppe_issues (item_id, issued_on);
        CREATE INDEX idx_ppe_items_status ON ppe_items (status, kind);
        """,
    ),
    (
        138,
        """
        CREATE TABLE lifting_slings (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            kind TEXT NOT NULL,
            rated_kg INTEGER NOT NULL,
            legs INTEGER NOT NULL DEFAULT 1,
            exam_interval_days INTEGER NOT NULL DEFAULT 180,
            cost_cents INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'in_service',
            notes TEXT NOT NULL DEFAULT '',
            actor TEXT,
            created_at TEXT NOT NULL
        );
        CREATE TABLE sling_exams (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            sling_id INTEGER NOT NULL REFERENCES lifting_slings (id),
            result TEXT NOT NULL,
            examined_on TEXT NOT NULL,
            notes TEXT NOT NULL DEFAULT '',
            actor TEXT,
            created_at TEXT NOT NULL
        );
        CREATE INDEX idx_sling_exams_sling ON sling_exams (sling_id, examined_on);
        CREATE INDEX idx_lifting_slings_status ON lifting_slings (status, kind);
        """,
    ),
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

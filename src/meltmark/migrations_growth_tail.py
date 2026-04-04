"""Append-only schema migrations continuing the growth
sequence. Never edit a shipped migration."""

_ID_CODE = "id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,"
_ACTOR = "actor TEXT NOT NULL, created_at TEXT NOT NULL"
_NOTES_COL = "notes TEXT NOT NULL DEFAULT '',"
_STATUS_OPEN_COL = "status TEXT NOT NULL DEFAULT 'open',"

GROWTH_TAIL_MIGRATIONS: tuple[tuple[int, str], ...] = (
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
    (
        91,
        f"""
        CREATE TABLE hot_work_permits (
            {_ID_CODE}
            area TEXT NOT NULL,
            location TEXT NOT NULL DEFAULT '',
            work_kind TEXT NOT NULL,
            valid_on TEXT NOT NULL,
            valid_minutes INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'issued',
            fire_watch TEXT NOT NULL DEFAULT '',
            started_at TEXT,
            work_ended_at TEXT,
            watch_ended_at TEXT,
            {_NOTES_COL}
            {_ACTOR});
        CREATE TABLE hot_work_checks (
            {_ID_CODE}
            permit_id INTEGER NOT NULL REFERENCES hot_work_permits(id),
            check_kind TEXT NOT NULL,
            result TEXT NOT NULL,
            checked_by TEXT NOT NULL,
            {_ACTOR},
            UNIQUE (permit_id, check_kind));
        CREATE INDEX idx_hot_work_permits_day
            ON hot_work_permits (valid_on, status);
        CREATE INDEX idx_hot_work_checks_permit
            ON hot_work_checks (permit_id, check_kind);
        """,
    ),
    (
        92,
        f"""
        CREATE TABLE dust_inspections (
            {_ID_CODE}
            unit TEXT NOT NULL,
            area TEXT NOT NULL DEFAULT '',
            inspected_on TEXT NOT NULL,
            differential_pressure_pa INTEGER NOT NULL,
            inlet_temp_c INTEGER,
            {_STATUS_OPEN_COL}
            verdict TEXT,
            {_NOTES_COL}
            {_ACTOR});
        CREATE TABLE dust_findings (
            {_ID_CODE}
            inspection_id INTEGER NOT NULL REFERENCES dust_inspections(id),
            component TEXT NOT NULL,
            condition TEXT NOT NULL,
            note TEXT NOT NULL DEFAULT '',
            {_ACTOR},
            UNIQUE (inspection_id, component));
        CREATE INDEX idx_dust_inspections_unit
            ON dust_inspections (unit, inspected_on);
        CREATE INDEX idx_dust_findings_inspection
            ON dust_findings (inspection_id, component);
        """,
    ),
    (
        93,
        f"""
        CREATE TABLE forklift_inspections (
            {_ID_CODE}
            truck TEXT NOT NULL,
            operator TEXT NOT NULL,
            inspected_on TEXT NOT NULL,
            shift TEXT NOT NULL DEFAULT '',
            hour_meter INTEGER,
            {_STATUS_OPEN_COL}
            verdict TEXT,
            {_NOTES_COL}
            {_ACTOR});
        CREATE TABLE forklift_findings (
            {_ID_CODE}
            inspection_id INTEGER NOT NULL REFERENCES forklift_inspections(id),
            component TEXT NOT NULL,
            condition TEXT NOT NULL,
            note TEXT NOT NULL DEFAULT '',
            {_ACTOR},
            UNIQUE (inspection_id, component));
        CREATE INDEX idx_forklift_inspections_truck
            ON forklift_inspections (truck, inspected_on);
        CREATE INDEX idx_forklift_findings_inspection
            ON forklift_findings (inspection_id, component);
        """,
    ),
    (
        94,
        f"""
        CREATE TABLE sequence_plans (
            {_ID_CODE}
            furnace_code TEXT NOT NULL,
            planned_on TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'draft',
            start_minute INTEGER NOT NULL DEFAULT 360,
            {_NOTES_COL}
            {_ACTOR});
        CREATE TABLE sequence_steps (
            {_ID_CODE}
            plan_id INTEGER NOT NULL REFERENCES sequence_plans(id),
            position INTEGER NOT NULL,
            heat_code TEXT NOT NULL,
            alloy_family TEXT NOT NULL,
            charge_kg INTEGER NOT NULL,
            melt_minutes INTEGER NOT NULL,
            due_minute INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'planned',
            {_ACTOR},
            UNIQUE (plan_id, position));
        CREATE TABLE changeover_rules (
            {_ID_CODE}
            from_family TEXT NOT NULL,
            to_family TEXT NOT NULL,
            minutes INTEGER NOT NULL,
            flush_kg INTEGER NOT NULL DEFAULT 0,
            {_ACTOR},
            UNIQUE (from_family, to_family));
        CREATE INDEX idx_sequence_plans_furnace
            ON sequence_plans (furnace_code, planned_on);
        CREATE INDEX idx_sequence_steps_plan
            ON sequence_steps (plan_id, position);
        """,
    ),
    (
        95,
        f"""
        CREATE TABLE charge_plans (
            {_ID_CODE}
            alloy_code TEXT NOT NULL,
            element TEXT NOT NULL,
            total_kg INTEGER NOT NULL,
            min_bp INTEGER NOT NULL,
            max_bp INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'draft',
            {_NOTES_COL}
            {_ACTOR});
        CREATE TABLE charge_candidates (
            {_ID_CODE}
            plan_id INTEGER NOT NULL REFERENCES charge_plans(id),
            material TEXT NOT NULL,
            cost_cents_per_kg INTEGER NOT NULL,
            element_bp INTEGER NOT NULL,
            available_kg INTEGER NOT NULL,
            carbon_milli_kg_per_kg INTEGER NOT NULL DEFAULT 0,
            {_ACTOR},
            UNIQUE (plan_id, material));
        CREATE TABLE charge_blends (
            {_ID_CODE}
            plan_id INTEGER NOT NULL REFERENCES charge_plans(id),
            candidate_code TEXT NOT NULL,
            kg INTEGER NOT NULL,
            {_ACTOR});
        CREATE INDEX idx_charge_plans_alloy
            ON charge_plans (alloy_code, status);
        CREATE INDEX idx_charge_candidates_plan
            ON charge_candidates (plan_id, cost_cents_per_kg);
        """,
    ),
    (
        96,
        f"""
        CREATE TABLE cooling_systems (
            {_ID_CODE}
            name TEXT NOT NULL,
            kind TEXT NOT NULL,
            serves TEXT NOT NULL DEFAULT '',
            volume_litres INTEGER NOT NULL,
            flow_litres_min INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'active',
            ph_min_milli INTEGER NOT NULL DEFAULT 7000,
            ph_max_milli INTEGER NOT NULL DEFAULT 9000,
            conductivity_max_us INTEGER NOT NULL DEFAULT 2500,
            hardness_max_mg_l INTEGER NOT NULL DEFAULT 300,
            cycles_max_milli INTEGER NOT NULL DEFAULT 4000,
            test_interval_days INTEGER NOT NULL DEFAULT 7,
            {_NOTES_COL}
            {_ACTOR});
        CREATE TABLE water_tests (
            {_ID_CODE}
            system_id INTEGER NOT NULL REFERENCES cooling_systems(id),
            tested_on TEXT NOT NULL,
            ph_milli INTEGER NOT NULL,
            conductivity_us INTEGER NOT NULL,
            makeup_conductivity_us INTEGER NOT NULL,
            hardness_mg_l INTEGER NOT NULL,
            chlorine_milli_mg_l INTEGER NOT NULL DEFAULT 0,
            verdict TEXT NOT NULL,
            cycles_milli INTEGER NOT NULL,
            {_ACTOR});
        CREATE TABLE water_treatments (
            {_ID_CODE}
            system_id INTEGER NOT NULL REFERENCES cooling_systems(id),
            kind TEXT NOT NULL,
            treated_on TEXT NOT NULL,
            quantity_milli INTEGER NOT NULL DEFAULT 0,
            unit TEXT NOT NULL DEFAULT '',
            cost_cents INTEGER NOT NULL DEFAULT 0,
            {_NOTES_COL}
            {_ACTOR});
        CREATE INDEX idx_cooling_systems_status
            ON cooling_systems (status, kind);
        CREATE INDEX idx_water_tests_system
            ON water_tests (system_id, tested_on);
        CREATE INDEX idx_water_treatments_system
            ON water_treatments (system_id, treated_on);
        """,
    ),
    (
        97,
        f"""
        CREATE TABLE compressors (
            {_ID_CODE}
            name TEXT NOT NULL,
            kind TEXT NOT NULL,
            rated_kw_milli INTEGER NOT NULL,
            rated_flow_litres_min INTEGER NOT NULL,
            header_pressure_deci_kpa INTEGER NOT NULL,
            specific_power_milli_kw_per_m3_min INTEGER NOT NULL,
            energy_cents_per_kwh INTEGER NOT NULL DEFAULT 0,
            running_hours_milli INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'standby',
            {_NOTES_COL}
            {_ACTOR});
        CREATE TABLE air_leaks (
            {_ID_CODE}
            compressor_id INTEGER REFERENCES compressors(id),
            location TEXT NOT NULL,
            orifice_milli_mm INTEGER NOT NULL,
            pressure_deci_kpa INTEGER NOT NULL,
            flow_litres_min_milli INTEGER NOT NULL,
            severity TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'open',
            found_on TEXT NOT NULL,
            repaired_on TEXT,
            repair_cost_cents INTEGER NOT NULL DEFAULT 0,
            {_NOTES_COL}
            {_ACTOR});
        CREATE TABLE air_readings (
            {_ID_CODE}
            compressor_id INTEGER NOT NULL REFERENCES compressors(id),
            read_on TEXT NOT NULL,
            pressure_deci_kpa INTEGER NOT NULL,
            dew_point_milli_c INTEGER NOT NULL,
            flow_litres_min INTEGER NOT NULL DEFAULT 0,
            energy_kwh_milli INTEGER NOT NULL DEFAULT 0,
            {_ACTOR});
        CREATE INDEX idx_compressors_status
            ON compressors (status, kind);
        CREATE INDEX idx_air_leaks_status
            ON air_leaks (status, severity);
        CREATE INDEX idx_air_readings_compressor
            ON air_readings (compressor_id, read_on);
        """,
    ),
    (
        98,
        f"""
        CREATE TABLE burners (
            {_ID_CODE}
            name TEXT NOT NULL,
            kind TEXT NOT NULL,
            furnace_code TEXT NOT NULL DEFAULT '',
            rated_kw_milli INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'standby',
            oxygen_min_bp INTEGER NOT NULL DEFAULT 100,
            oxygen_max_bp INTEGER NOT NULL DEFAULT 400,
            co_max_ppm INTEGER NOT NULL DEFAULT 100,
            safety_test_interval_days INTEGER NOT NULL DEFAULT 90,
            {_NOTES_COL}
            {_ACTOR});
        CREATE TABLE flue_readings (
            {_ID_CODE}
            burner_id INTEGER NOT NULL REFERENCES burners(id),
            read_on TEXT NOT NULL,
            oxygen_bp INTEGER NOT NULL,
            co_ppm INTEGER NOT NULL DEFAULT 0,
            flue_temp_c INTEGER NOT NULL DEFAULT 0,
            excess_air_bp INTEGER NOT NULL,
            verdict TEXT NOT NULL,
            {_ACTOR});
        CREATE TABLE burner_safety_tests (
            {_ID_CODE}
            burner_id INTEGER NOT NULL REFERENCES burners(id),
            kind TEXT NOT NULL,
            tested_on TEXT NOT NULL,
            result TEXT NOT NULL,
            next_due_on TEXT NOT NULL,
            {_NOTES_COL}
            {_ACTOR});
        CREATE INDEX idx_burners_status
            ON burners (status, kind);
        CREATE INDEX idx_flue_readings_burner
            ON flue_readings (burner_id, read_on);
        CREATE INDEX idx_burner_safety_tests_burner
            ON burner_safety_tests (burner_id, kind, tested_on);
        """,
    ),
    (
        99,
        f"""
        CREATE TABLE quench_tanks (
            {_ID_CODE}
            name TEXT NOT NULL,
            medium TEXT NOT NULL,
            volume_litres INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'in_service',
            temp_min_c INTEGER NOT NULL DEFAULT 40,
            temp_max_c INTEGER NOT NULL DEFAULT 80,
            concentration_min_bp INTEGER NOT NULL DEFAULT 0,
            concentration_max_bp INTEGER NOT NULL DEFAULT 10000,
            agitation_min_litres_min INTEGER NOT NULL DEFAULT 0,
            test_interval_days INTEGER NOT NULL DEFAULT 7,
            {_NOTES_COL}
            {_ACTOR});
        CREATE TABLE quench_tests (
            {_ID_CODE}
            tank_id INTEGER NOT NULL REFERENCES quench_tanks(id),
            tested_on TEXT NOT NULL,
            temp_c INTEGER NOT NULL,
            concentration_bp INTEGER NOT NULL DEFAULT 0,
            agitation_litres_min INTEGER NOT NULL DEFAULT 0,
            verdict TEXT NOT NULL,
            {_ACTOR});
        CREATE TABLE quench_loads (
            {_ID_CODE}
            tank_id INTEGER NOT NULL REFERENCES quench_tanks(id),
            part_number TEXT NOT NULL,
            mass_kg INTEGER NOT NULL,
            entry_temp_c INTEGER NOT NULL,
            loaded_on TEXT NOT NULL,
            bath_temp_after_c INTEGER,
            {_NOTES_COL}
            {_ACTOR});
        CREATE INDEX idx_quench_tanks_status
            ON quench_tanks (status, medium);
        CREATE INDEX idx_quench_tests_tank
            ON quench_tests (tank_id, tested_on);
        CREATE INDEX idx_quench_loads_tank
            ON quench_loads (tank_id, loaded_on);
        """,
    ),
    (
        100,
        f"""
        CREATE TABLE blast_machines (
            {_ID_CODE}
            name TEXT NOT NULL,
            kind TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'standby',
            media_kind TEXT NOT NULL,
            media_size_milli_mm INTEGER NOT NULL,
            wheel_kw_milli INTEGER NOT NULL DEFAULT 0,
            profile_min_milli_mm INTEGER NOT NULL DEFAULT 0,
            profile_max_milli_mm INTEGER NOT NULL DEFAULT 0,
            {_NOTES_COL}
            {_ACTOR});
        CREATE TABLE blast_runs (
            {_ID_CODE}
            machine_id INTEGER NOT NULL REFERENCES blast_machines(id),
            part_number TEXT NOT NULL,
            quantity INTEGER NOT NULL,
            run_on TEXT NOT NULL,
            minutes INTEGER NOT NULL,
            grade TEXT NOT NULL,
            profile_milli_mm INTEGER NOT NULL DEFAULT 0,
            verdict TEXT NOT NULL,
            {_ACTOR});
        CREATE TABLE media_topups (
            {_ID_CODE}
            machine_id INTEGER NOT NULL REFERENCES blast_machines(id),
            topped_on TEXT NOT NULL,
            kg INTEGER NOT NULL,
            cost_cents INTEGER NOT NULL DEFAULT 0,
            {_NOTES_COL}
            {_ACTOR});
        CREATE INDEX idx_blast_machines_status
            ON blast_machines (status, kind);
        CREATE INDEX idx_blast_runs_machine
            ON blast_runs (machine_id, run_on);
        CREATE INDEX idx_media_topups_machine
            ON media_topups (machine_id, topped_on);
        """,
    ),
    (
        101,
        f"""
        CREATE TABLE induction_coils (
            {_ID_CODE}
            furnace_code TEXT NOT NULL,
            turns INTEGER NOT NULL,
            rated_kw_milli INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'in_service',
            insulation_min_megaohm_milli INTEGER NOT NULL DEFAULT 1000,
            outlet_temp_max_c INTEGER NOT NULL DEFAULT 60,
            test_interval_days INTEGER NOT NULL DEFAULT 30,
            {_NOTES_COL}
            {_ACTOR});
        CREATE TABLE coil_tests (
            {_ID_CODE}
            coil_id INTEGER NOT NULL REFERENCES induction_coils(id),
            tested_on TEXT NOT NULL,
            insulation_megaohm_milli INTEGER NOT NULL,
            outlet_temp_c INTEGER NOT NULL DEFAULT 0,
            inlet_temp_c INTEGER NOT NULL DEFAULT 0,
            verdict TEXT NOT NULL,
            {_ACTOR});
        CREATE TABLE coil_repairs (
            {_ID_CODE}
            coil_id INTEGER NOT NULL REFERENCES induction_coils(id),
            repaired_on TEXT NOT NULL,
            description TEXT NOT NULL,
            cost_cents INTEGER NOT NULL DEFAULT 0,
            downtime_minutes INTEGER NOT NULL DEFAULT 0,
            {_ACTOR});
        CREATE INDEX idx_induction_coils_furnace
            ON induction_coils (furnace_code, status);
        CREATE INDEX idx_coil_tests_coil
            ON coil_tests (coil_id, tested_on);
        CREATE INDEX idx_coil_repairs_coil
            ON coil_repairs (coil_id, repaired_on);
        """,
    ),
    (
        102,
        f"""
        CREATE TABLE coating_lines (
            {_ID_CODE}
            name TEXT NOT NULL,
            kind TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'standby',
            film_min_micron INTEGER NOT NULL,
            film_max_micron INTEGER NOT NULL,
            cure_min_c INTEGER NOT NULL DEFAULT 0,
            cure_max_c INTEGER NOT NULL DEFAULT 0,
            {_NOTES_COL}
            {_ACTOR});
        CREATE TABLE coating_runs (
            {_ID_CODE}
            line_id INTEGER NOT NULL REFERENCES coating_lines(id),
            part_number TEXT NOT NULL,
            quantity INTEGER NOT NULL,
            run_on TEXT NOT NULL,
            film_micron INTEGER NOT NULL,
            cure_temp_c INTEGER NOT NULL DEFAULT 0,
            verdict TEXT NOT NULL,
            {_ACTOR});
        CREATE TABLE coating_materials (
            {_ID_CODE}
            line_id INTEGER NOT NULL REFERENCES coating_lines(id),
            used_on TEXT NOT NULL,
            kg INTEGER NOT NULL,
            cost_cents INTEGER NOT NULL DEFAULT 0,
            {_NOTES_COL}
            {_ACTOR});
        CREATE INDEX idx_coating_lines_status
            ON coating_lines (status, kind);
        CREATE INDEX idx_coating_runs_line
            ON coating_runs (line_id, run_on);
        CREATE INDEX idx_coating_materials_line
            ON coating_materials (line_id, used_on);
        """,
    ),
)

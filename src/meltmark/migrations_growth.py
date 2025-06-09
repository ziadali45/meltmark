"""Append-only schema migrations for the growth modules, continuing
the single sequence in migrations.py. Never edit a shipped
migration; add the next number here."""

_ID_CODE = "id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,"
_ACTOR = "actor TEXT NOT NULL, created_at TEXT NOT NULL"
_NOTES_COL = "notes TEXT NOT NULL DEFAULT '',"
_STATUS_OPEN_COL = "status TEXT NOT NULL DEFAULT 'open',"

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
    (
        76,
        f"""
        CREATE TABLE mech_test_batches (
            {_ID_CODE}
            heat_id INTEGER REFERENCES heats(id),
            part_number TEXT NOT NULL DEFAULT '',
            alloy_code TEXT NOT NULL DEFAULT '',
            standard TEXT NOT NULL DEFAULT '',
            lab TEXT NOT NULL DEFAULT '',
            tested_on TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'open',
            result TEXT,
            completed_on TEXT,
            notes TEXT NOT NULL DEFAULT '',
            {_ACTOR});
        CREATE TABLE mech_specimens (
            {_ID_CODE}
            batch_id INTEGER NOT NULL REFERENCES mech_test_batches(id),
            kind TEXT NOT NULL,
            source TEXT NOT NULL,
            tensile_mpa INTEGER,
            yield_mpa INTEGER,
            elongation_bp INTEGER,
            hardness_hb INTEGER,
            impact_j INTEGER,
            min_tensile_mpa INTEGER NOT NULL DEFAULT 0,
            min_yield_mpa INTEGER NOT NULL DEFAULT 0,
            min_elongation_bp INTEGER NOT NULL DEFAULT 0,
            verdict TEXT NOT NULL,
            {_ACTOR});
        CREATE INDEX idx_mech_batches_heat
            ON mech_test_batches (heat_id, status);
        CREATE INDEX idx_mech_specimens_batch
            ON mech_specimens (batch_id, verdict);
        """,
    ),
    (
        77,
        f"""
        CREATE TABLE micro_samples (
            {_ID_CODE}
            heat_id INTEGER REFERENCES heats(id),
            part_number TEXT NOT NULL DEFAULT '',
            alloy_code TEXT NOT NULL DEFAULT '',
            location TEXT NOT NULL DEFAULT '',
            etchant TEXT NOT NULL DEFAULT 'nital',
            prepared_on TEXT NOT NULL,
            target_nodularity_bp INTEGER NOT NULL DEFAULT 0,
            ferrite_min_bp INTEGER NOT NULL DEFAULT 0,
            ferrite_max_bp INTEGER NOT NULL DEFAULT 10000,
            status TEXT NOT NULL DEFAULT 'open',
            verdict TEXT,
            rated_on TEXT,
            notes TEXT NOT NULL DEFAULT '',
            {_ACTOR});
        CREATE TABLE micro_fields (
            {_ID_CODE}
            sample_id INTEGER NOT NULL REFERENCES micro_samples(id),
            magnification INTEGER NOT NULL,
            graphite_form TEXT NOT NULL,
            graphite_size INTEGER NOT NULL,
            nodularity_bp INTEGER NOT NULL,
            ferrite_bp INTEGER NOT NULL,
            pearlite_bp INTEGER NOT NULL,
            {_ACTOR});
        CREATE INDEX idx_micro_samples_heat
            ON micro_samples (heat_id, status);
        CREATE INDEX idx_micro_fields_sample
            ON micro_fields (sample_id, graphite_form);
        """,
    ),
    (
        78,
        f"""
        CREATE TABLE gating_designs (
            {_ID_CODE}
            part_number TEXT NOT NULL,
            revision TEXT NOT NULL DEFAULT 'A',
            system TEXT NOT NULL,
            sprue_area_mm2 INTEGER NOT NULL,
            runner_area_mm2 INTEGER NOT NULL,
            ingate_area_mm2 INTEGER NOT NULL,
            casting_g INTEGER NOT NULL,
            gating_g INTEGER NOT NULL,
            pour_time_s INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'draft',
            approved_by TEXT NOT NULL DEFAULT '',
            approved_on TEXT,
            notes TEXT NOT NULL DEFAULT '',
            {_ACTOR},
            UNIQUE (part_number, revision));
        CREATE TABLE gating_trials (
            {_ID_CODE}
            design_id INTEGER NOT NULL REFERENCES gating_designs(id),
            heat_id INTEGER REFERENCES heats(id),
            poured_on TEXT NOT NULL,
            molds_poured INTEGER NOT NULL,
            molds_good INTEGER NOT NULL,
            misruns INTEGER NOT NULL DEFAULT 0,
            verdict TEXT NOT NULL,
            {_ACTOR});
        CREATE INDEX idx_gating_designs_part
            ON gating_designs (part_number, status);
        CREATE INDEX idx_gating_trials_design
            ON gating_trials (design_id, verdict);
        """,
    ),
    (
        79,
        f"""
        CREATE TABLE curve_samples (
            {_ID_CODE}
            heat_id INTEGER REFERENCES heats(id),
            alloy_code TEXT NOT NULL DEFAULT '',
            cup_kind TEXT NOT NULL DEFAULT 'plain',
            sampled_on TEXT NOT NULL,
            liquidus_min_c INTEGER NOT NULL DEFAULT 0,
            liquidus_max_c INTEGER NOT NULL DEFAULT 2000,
            status TEXT NOT NULL DEFAULT 'recording',
            verdict TEXT,
            liquidus_c INTEGER,
            notes TEXT NOT NULL DEFAULT '',
            {_ACTOR});
        CREATE TABLE curve_points (
            {_ID_CODE}
            sample_id INTEGER NOT NULL REFERENCES curve_samples(id),
            elapsed_s INTEGER NOT NULL,
            temp_c INTEGER NOT NULL,
            {_ACTOR},
            UNIQUE (sample_id, elapsed_s));
        CREATE INDEX idx_curve_samples_heat
            ON curve_samples (heat_id, status);
        CREATE INDEX idx_curve_points_sample
            ON curve_points (sample_id, elapsed_s);
        """,
    ),
    (
        80,
        f"""
        CREATE TABLE material_declarations (
            {_ID_CODE}
            part_number TEXT NOT NULL,
            customer_code TEXT NOT NULL DEFAULT '',
            part_weight_g INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'draft',
            submitted_on TEXT,
            decided_on TEXT,
            decision_reason TEXT NOT NULL DEFAULT '',
            notes TEXT NOT NULL DEFAULT '',
            {_ACTOR});
        CREATE TABLE declared_substances (
            {_ID_CODE}
            declaration_id INTEGER NOT NULL
                REFERENCES material_declarations(id),
            name TEXT NOT NULL,
            cas_number TEXT NOT NULL DEFAULT '',
            category TEXT NOT NULL,
            mass_g INTEGER NOT NULL,
            {_ACTOR});
        CREATE INDEX idx_declarations_part
            ON material_declarations (part_number, status);
        CREATE INDEX idx_substances_declaration
            ON declared_substances (declaration_id, category);
        """,
    ),
    (
        81,
        f"""
        CREATE TABLE lifting_equipment (
            {_ID_CODE}
            kind TEXT NOT NULL,
            description TEXT NOT NULL DEFAULT '',
            rated_kg INTEGER NOT NULL,
            interval_days INTEGER NOT NULL DEFAULT 180,
            status TEXT NOT NULL DEFAULT 'in_service',
            next_due_on TEXT,
            notes TEXT NOT NULL DEFAULT '',
            {_ACTOR});
        CREATE TABLE lifting_inspections (
            {_ID_CODE}
            equipment_id INTEGER NOT NULL REFERENCES lifting_equipment(id),
            inspected_on TEXT NOT NULL,
            inspector TEXT NOT NULL,
            result TEXT NOT NULL,
            defects TEXT NOT NULL DEFAULT '',
            {_ACTOR});
        CREATE INDEX idx_lifting_status_due
            ON lifting_equipment (status, next_due_on);
        CREATE INDEX idx_lifting_inspections_equipment
            ON lifting_inspections (equipment_id, inspected_on);
        """,
    ),
    (
        82,
        f"""
        CREATE TABLE vibration_surveys (
            {_ID_CODE}
            machine_code TEXT NOT NULL,
            surveyed_on TEXT NOT NULL,
            zone_b_milli INTEGER NOT NULL,
            zone_c_milli INTEGER NOT NULL,
            zone_d_milli INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'open',
            worst_zone TEXT,
            notes TEXT NOT NULL DEFAULT '',
            {_ACTOR});
        CREATE TABLE vibration_readings (
            {_ID_CODE}
            survey_id INTEGER NOT NULL REFERENCES vibration_surveys(id),
            point TEXT NOT NULL,
            axis TEXT NOT NULL,
            velocity_milli INTEGER NOT NULL,
            zone TEXT NOT NULL,
            {_ACTOR});
        CREATE INDEX idx_vibration_surveys_machine
            ON vibration_surveys (machine_code, surveyed_on);
        CREATE INDEX idx_vibration_readings_survey
            ON vibration_readings (survey_id, zone);
        """,
    ),
    (
        83,
        f"""
        CREATE TABLE oil_samples (
            {_ID_CODE}
            machine_code TEXT NOT NULL,
            sampled_on TEXT NOT NULL,
            viscosity_milli INTEGER NOT NULL,
            viscosity_min_milli INTEGER NOT NULL,
            viscosity_max_milli INTEGER NOT NULL,
            water_ppm INTEGER NOT NULL DEFAULT 0,
            max_water_ppm INTEGER NOT NULL,
            metal_limit_ppm INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'open',
            verdict TEXT,
            notes TEXT NOT NULL DEFAULT '',
            {_ACTOR});
        CREATE TABLE oil_metals (
            {_ID_CODE}
            sample_id INTEGER NOT NULL REFERENCES oil_samples(id),
            metal TEXT NOT NULL,
            ppm INTEGER NOT NULL,
            {_ACTOR},
            UNIQUE (sample_id, metal));
        CREATE INDEX idx_oil_samples_machine
            ON oil_samples (machine_code, sampled_on);
        CREATE INDEX idx_oil_metals_sample
            ON oil_metals (sample_id, metal);
        """,
    ),
    (
        84,
        f"""
        CREATE TABLE kaizen_suggestions (
            {_ID_CODE}
            title TEXT NOT NULL,
            area TEXT NOT NULL DEFAULT '',
            category TEXT NOT NULL,
            proposer TEXT NOT NULL,
            submitted_on TEXT NOT NULL,
            annual_saving_cents INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'submitted',
            decided_on TEXT,
            decision_reason TEXT NOT NULL DEFAULT '',
            implemented_on TEXT,
            notes TEXT NOT NULL DEFAULT '',
            {_ACTOR});
        CREATE TABLE kaizen_actions (
            {_ID_CODE}
            suggestion_id INTEGER NOT NULL REFERENCES kaizen_suggestions(id),
            description TEXT NOT NULL,
            owner TEXT NOT NULL,
            due_on TEXT,
            done_on TEXT,
            {_ACTOR});
        CREATE INDEX idx_kaizen_status
            ON kaizen_suggestions (status, category);
        CREATE INDEX idx_kaizen_actions_suggestion
            ON kaizen_actions (suggestion_id, done_on);
        """,
    ),
    (
        85,
        f"""
        CREATE TABLE five_s_audits (
            {_ID_CODE}
            area TEXT NOT NULL,
            audited_on TEXT NOT NULL,
            auditor TEXT NOT NULL,
            target_bp INTEGER NOT NULL DEFAULT 8000,
            status TEXT NOT NULL DEFAULT 'open',
            total_score INTEGER,
            notes TEXT NOT NULL DEFAULT '',
            {_ACTOR});
        CREATE TABLE five_s_scores (
            {_ID_CODE}
            audit_id INTEGER NOT NULL REFERENCES five_s_audits(id),
            pillar TEXT NOT NULL,
            score INTEGER NOT NULL,
            findings TEXT NOT NULL DEFAULT '',
            {_ACTOR},
            UNIQUE (audit_id, pillar));
        CREATE INDEX idx_five_s_area
            ON five_s_audits (area, audited_on);
        CREATE INDEX idx_five_s_scores_audit
            ON five_s_scores (audit_id, pillar);
        """,
    ),
    (
        86,
        f"""
        CREATE TABLE silica_samples (
            {_ID_CODE}
            area TEXT NOT NULL,
            task TEXT NOT NULL,
            worker TEXT NOT NULL,
            sampled_on TEXT NOT NULL,
            shift_minutes INTEGER NOT NULL,
            limit_ug_m3 INTEGER NOT NULL DEFAULT 50,
            {_STATUS_OPEN_COL}
            twa_ug_m3 INTEGER,
            verdict TEXT,
            {_NOTES_COL}
            {_ACTOR});
        CREATE TABLE silica_readings (
            {_ID_CODE}
            sample_id INTEGER NOT NULL REFERENCES silica_samples(id),
            period_minutes INTEGER NOT NULL,
            concentration_ug_m3 INTEGER NOT NULL,
            location TEXT NOT NULL DEFAULT '',
            {_ACTOR});
        CREATE INDEX idx_silica_samples_area
            ON silica_samples (area, sampled_on);
        CREATE INDEX idx_silica_readings_sample
            ON silica_readings (sample_id, period_minutes);
        """,
    ),
    (
        87,
        f"""
        CREATE TABLE noise_surveys (
            {_ID_CODE}
            area TEXT NOT NULL,
            task TEXT NOT NULL,
            worker TEXT NOT NULL,
            surveyed_on TEXT NOT NULL,
            shift_minutes INTEGER NOT NULL,
            criterion_db INTEGER NOT NULL DEFAULT 85,
            exchange_db INTEGER NOT NULL DEFAULT 3,
            {_STATUS_OPEN_COL}
            dose_bp INTEGER,
            twa_db_milli INTEGER,
            verdict TEXT,
            {_NOTES_COL}
            {_ACTOR});
        CREATE TABLE noise_readings (
            {_ID_CODE}
            survey_id INTEGER NOT NULL REFERENCES noise_surveys(id),
            period_minutes INTEGER NOT NULL,
            level_db INTEGER NOT NULL,
            location TEXT NOT NULL DEFAULT '',
            {_ACTOR});
        CREATE INDEX idx_noise_surveys_area
            ON noise_surveys (area, surveyed_on);
        CREATE INDEX idx_noise_readings_survey
            ON noise_readings (survey_id, period_minutes);
        """,
    ),
    (
        88,
        f"""
        CREATE TABLE heat_stress_surveys (
            {_ID_CODE}
            area TEXT NOT NULL,
            category TEXT NOT NULL,
            worker TEXT NOT NULL,
            surveyed_on TEXT NOT NULL,
            shift_minutes INTEGER NOT NULL,
            acclimatised INTEGER NOT NULL DEFAULT 1,
            limit_wbgt_milli INTEGER NOT NULL,
            {_STATUS_OPEN_COL}
            avg_wbgt_milli INTEGER,
            verdict TEXT,
            {_NOTES_COL}
            {_ACTOR});
        CREATE TABLE heat_stress_readings (
            {_ID_CODE}
            survey_id INTEGER NOT NULL REFERENCES heat_stress_surveys(id),
            period_minutes INTEGER NOT NULL,
            wbgt_milli INTEGER NOT NULL,
            location TEXT NOT NULL DEFAULT '',
            {_ACTOR});
        CREATE INDEX idx_heat_stress_area
            ON heat_stress_surveys (area, surveyed_on);
        CREATE INDEX idx_heat_stress_readings
            ON heat_stress_readings (survey_id, period_minutes);
        """,
    ),
    (
        89,
        f"""
        CREATE TABLE respirator_fit_tests (
            {_ID_CODE}
            worker TEXT NOT NULL,
            area TEXT NOT NULL DEFAULT '',
            mask_model TEXT NOT NULL,
            mask_size TEXT NOT NULL DEFAULT '',
            kind TEXT NOT NULL,
            method TEXT NOT NULL,
            tested_on TEXT NOT NULL,
            required_factor INTEGER NOT NULL,
            {_STATUS_OPEN_COL}
            overall_factor INTEGER,
            verdict TEXT,
            next_due_on TEXT,
            {_NOTES_COL}
            {_ACTOR});
        CREATE TABLE respirator_fit_exercises (
            {_ID_CODE}
            test_id INTEGER NOT NULL REFERENCES respirator_fit_tests(id),
            exercise TEXT NOT NULL,
            fit_factor INTEGER,
            result TEXT NOT NULL DEFAULT '',
            {_ACTOR},
            UNIQUE (test_id, exercise));
        CREATE INDEX idx_fit_tests_worker
            ON respirator_fit_tests (worker, tested_on);
        CREATE INDEX idx_fit_exercises_test
            ON respirator_fit_exercises (test_id, exercise);
        """,
    ),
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
    (
        103,
        f"""
        CREATE TABLE reclaimers (
            {_ID_CODE}
            name TEXT NOT NULL,
            kind TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'standby',
            capacity_kg_per_hour INTEGER NOT NULL,
            recovery_min_bp INTEGER NOT NULL DEFAULT 8000,
            loi_max_bp INTEGER NOT NULL DEFAULT 100,
            {_NOTES_COL}
            {_ACTOR});
        CREATE TABLE reclaim_batches (
            {_ID_CODE}
            reclaimer_id INTEGER NOT NULL REFERENCES reclaimers(id),
            run_on TEXT NOT NULL,
            input_kg INTEGER NOT NULL,
            output_kg INTEGER NOT NULL,
            loi_bp INTEGER NOT NULL DEFAULT 0,
            verdict TEXT NOT NULL,
            {_ACTOR});
        CREATE TABLE reclaim_energy (
            {_ID_CODE}
            reclaimer_id INTEGER NOT NULL REFERENCES reclaimers(id),
            used_on TEXT NOT NULL,
            kwh_milli INTEGER NOT NULL,
            cost_cents INTEGER NOT NULL DEFAULT 0,
            {_NOTES_COL}
            {_ACTOR});
        CREATE INDEX idx_reclaimers_status
            ON reclaimers (status, kind);
        CREATE INDEX idx_reclaim_batches_reclaimer
            ON reclaim_batches (reclaimer_id, run_on);
        CREATE INDEX idx_reclaim_energy_reclaimer
            ON reclaim_energy (reclaimer_id, used_on);
        """,
    ),
    (
        104,
        f"""
        CREATE TABLE core_stores (
            {_ID_CODE}
            name TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'open',
            humidity_max_bp INTEGER NOT NULL DEFAULT 6000,
            shelf_life_days INTEGER NOT NULL DEFAULT 14,
            {_NOTES_COL}
            {_ACTOR});
        CREATE TABLE core_batches (
            {_ID_CODE}
            store_id INTEGER NOT NULL REFERENCES core_stores(id),
            part_number TEXT NOT NULL,
            quantity INTEGER NOT NULL,
            stored_on TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'stored',
            {_ACTOR});
        CREATE TABLE core_store_readings (
            {_ID_CODE}
            store_id INTEGER NOT NULL REFERENCES core_stores(id),
            read_on TEXT NOT NULL,
            humidity_bp INTEGER NOT NULL,
            temperature_c INTEGER NOT NULL DEFAULT 0,
            verdict TEXT NOT NULL,
            {_ACTOR});
        CREATE INDEX idx_core_stores_status
            ON core_stores (status);
        CREATE INDEX idx_core_batches_store
            ON core_batches (store_id, stored_on);
        CREATE INDEX idx_core_store_readings_store
            ON core_store_readings (store_id, read_on);
        """,
    ),
    (
        105,
        f"""
        CREATE TABLE fettling_cells (
            {_ID_CODE}
            name TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'standby',
            wheel_kind TEXT NOT NULL,
            wheel_diameter_min_mm INTEGER NOT NULL,
            extraction_min_milli_ms INTEGER NOT NULL DEFAULT 500,
            {_NOTES_COL}
            {_ACTOR});
        CREATE TABLE wheel_checks (
            {_ID_CODE}
            cell_id INTEGER NOT NULL REFERENCES fettling_cells(id),
            checked_on TEXT NOT NULL,
            wheel_diameter_mm INTEGER NOT NULL,
            extraction_milli_ms INTEGER NOT NULL DEFAULT 0,
            result TEXT NOT NULL,
            {_ACTOR});
        CREATE TABLE fettling_shifts (
            {_ID_CODE}
            cell_id INTEGER NOT NULL REFERENCES fettling_cells(id),
            part_number TEXT NOT NULL,
            quantity INTEGER NOT NULL,
            minutes INTEGER NOT NULL,
            worked_on TEXT NOT NULL,
            {_ACTOR});
        CREATE INDEX idx_fettling_cells_status
            ON fettling_cells (status, wheel_kind);
        CREATE INDEX idx_wheel_checks_cell
            ON wheel_checks (cell_id, checked_on);
        CREATE INDEX idx_fettling_shifts_cell
            ON fettling_shifts (cell_id, worked_on);
        """,
    ),
    (
        106,
        f"""
        CREATE TABLE shakeout_lines (
            {_ID_CODE}
            name TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'standby',
            temp_max_c INTEGER NOT NULL,
            cooling_min_minutes INTEGER NOT NULL DEFAULT 0,
            {_NOTES_COL}
            {_ACTOR});
        CREATE TABLE shakeout_runs (
            {_ID_CODE}
            line_id INTEGER NOT NULL REFERENCES shakeout_lines(id),
            part_number TEXT NOT NULL,
            quantity INTEGER NOT NULL,
            run_on TEXT NOT NULL,
            temp_c INTEGER NOT NULL,
            cooling_minutes INTEGER NOT NULL DEFAULT 0,
            verdict TEXT NOT NULL,
            {_ACTOR});
        CREATE TABLE sand_returns (
            {_ID_CODE}
            line_id INTEGER NOT NULL REFERENCES shakeout_lines(id),
            returned_on TEXT NOT NULL,
            kg INTEGER NOT NULL,
            {_NOTES_COL}
            {_ACTOR});
        CREATE INDEX idx_shakeout_lines_status
            ON shakeout_lines (status);
        CREATE INDEX idx_shakeout_runs_line
            ON shakeout_runs (line_id, run_on);
        CREATE INDEX idx_sand_returns_line
            ON sand_returns (line_id, returned_on);
        """,
    ),
    (
        107,
        f"""
        CREATE TABLE dispatch_bays (
            {_ID_CODE}
            name TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'open',
            weight_limit_kg INTEGER NOT NULL,
            {_NOTES_COL}
            {_ACTOR});
        CREATE TABLE loadings (
            {_ID_CODE}
            bay_id INTEGER NOT NULL REFERENCES dispatch_bays(id),
            vehicle_ref TEXT NOT NULL,
            loaded_on TEXT NOT NULL,
            weight_kg INTEGER NOT NULL,
            quantity INTEGER NOT NULL DEFAULT 0,
            restraint TEXT NOT NULL,
            verdict TEXT NOT NULL,
            {_ACTOR});
        CREATE TABLE bay_checks (
            {_ID_CODE}
            bay_id INTEGER NOT NULL REFERENCES dispatch_bays(id),
            checked_on TEXT NOT NULL,
            result TEXT NOT NULL,
            {_NOTES_COL}
            {_ACTOR});
        CREATE INDEX idx_dispatch_bays_status
            ON dispatch_bays (status);
        CREATE INDEX idx_loadings_bay
            ON loadings (bay_id, loaded_on);
        CREATE INDEX idx_bay_checks_bay
            ON bay_checks (bay_id, checked_on);
        """,
    ),
    (
        108,
        f"""
        CREATE TABLE pattern_racks (
            {_ID_CODE}
            name TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'open',
            capacity INTEGER NOT NULL,
            {_NOTES_COL}
            {_ACTOR});
        CREATE TABLE pattern_inspections (
            {_ID_CODE}
            rack_id INTEGER NOT NULL REFERENCES pattern_racks(id),
            pattern_code TEXT NOT NULL,
            inspected_on TEXT NOT NULL,
            condition TEXT NOT NULL,
            {_NOTES_COL}
            {_ACTOR});
        CREATE TABLE pattern_repairs (
            {_ID_CODE}
            rack_id INTEGER NOT NULL REFERENCES pattern_racks(id),
            pattern_code TEXT NOT NULL,
            opened_on TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'open',
            cost_cents INTEGER NOT NULL DEFAULT 0,
            {_NOTES_COL}
            {_ACTOR});
        CREATE TABLE pattern_loans (
            {_ID_CODE}
            rack_id INTEGER NOT NULL REFERENCES pattern_racks(id),
            pattern_code TEXT NOT NULL,
            borrower TEXT NOT NULL,
            loaned_on TEXT NOT NULL,
            due_on TEXT NOT NULL,
            returned_on TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'out',
            {_ACTOR});
        CREATE INDEX idx_pattern_racks_status
            ON pattern_racks (status);
        CREATE INDEX idx_pattern_inspections_rack
            ON pattern_inspections (rack_id, inspected_on);
        CREATE INDEX idx_pattern_repairs_rack
            ON pattern_repairs (rack_id, opened_on);
        CREATE INDEX idx_pattern_loans_rack
            ON pattern_loans (rack_id, due_on);
        """,
    ),
)

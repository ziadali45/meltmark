"""Append-only schema migrations for the launch and operations
modules, split from migrations.py so neither file grows without
bound. Numbers continue the single sequence in migrations.py; never
edit a shipped migration, add the next number here. The id/code and
actor/created_at column pairs every table carries are named once
below and interpolated, so the SQL each migration runs is unchanged."""

_ID_CODE = "id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,"
_ACTOR = "actor TEXT NOT NULL, created_at TEXT NOT NULL"

LAUNCH_MIGRATIONS: tuple[tuple[int, str], ...] = (
    (
        44,
        f"""
        CREATE TABLE apqp_programmes (
            {_ID_CODE}
            part_number TEXT NOT NULL, revision TEXT NOT NULL DEFAULT '',
            customer_code TEXT NOT NULL, title TEXT NOT NULL,
            phase TEXT NOT NULL DEFAULT 'planning',
            status TEXT NOT NULL DEFAULT 'active',
            owner TEXT NOT NULL DEFAULT '', sop_on TEXT,
            {_ACTOR});
        CREATE TABLE apqp_deliverables (
            {_ID_CODE}
            programme_id INTEGER NOT NULL REFERENCES apqp_programmes(id),
            phase TEXT NOT NULL, title TEXT NOT NULL,
            owner TEXT NOT NULL DEFAULT '', due_on TEXT,
            status TEXT NOT NULL DEFAULT 'pending',
            evidence TEXT NOT NULL DEFAULT '', completed_on TEXT,
            {_ACTOR});
        CREATE TABLE apqp_gates (
            {_ID_CODE}
            programme_id INTEGER NOT NULL REFERENCES apqp_programmes(id),
            phase TEXT NOT NULL, decision TEXT NOT NULL,
            reviewer TEXT NOT NULL, reviewed_on TEXT NOT NULL,
            conditions TEXT NOT NULL DEFAULT '',
            {_ACTOR});
        CREATE TABLE apqp_milestones (
            {_ID_CODE}
            programme_id INTEGER NOT NULL REFERENCES apqp_programmes(id),
            title TEXT NOT NULL, planned_on TEXT NOT NULL,
            forecast_on TEXT, actual_on TEXT,
            {_ACTOR});
        CREATE TABLE launch_readiness_items (
            {_ID_CODE}
            programme_id INTEGER NOT NULL REFERENCES apqp_programmes(id),
            area TEXT NOT NULL, title TEXT NOT NULL,
            owner TEXT NOT NULL DEFAULT '', due_on TEXT,
            status TEXT NOT NULL DEFAULT 'open',
            evidence TEXT NOT NULL DEFAULT '', closed_on TEXT,
            {_ACTOR});
        CREATE INDEX idx_apqp_deliverables_prog
            ON apqp_deliverables (programme_id, phase, status);
        CREATE INDEX idx_apqp_gates_prog ON apqp_gates (programme_id, phase);
        CREATE INDEX idx_apqp_milestones_prog ON apqp_milestones (programme_id, planned_on);
        CREATE INDEX idx_readiness_prog ON launch_readiness_items (programme_id, status);
        """,
    ),
    (
        45,
        f"""
        CREATE TABLE quality_cost_entries (
            {_ID_CODE}
            category TEXT NOT NULL, subcategory TEXT NOT NULL DEFAULT 'other',
            amount_cents INTEGER NOT NULL, incurred_on TEXT NOT NULL,
            customer_code TEXT NOT NULL DEFAULT '',
            part_number TEXT NOT NULL DEFAULT '',
            source_ref TEXT NOT NULL DEFAULT '', notes TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'recorded',
            void_reason TEXT NOT NULL DEFAULT '',
            {_ACTOR});
        CREATE TABLE quality_cost_targets (
            {_ID_CODE}
            period TEXT NOT NULL, category TEXT NOT NULL,
            target_cents INTEGER NOT NULL,
            {_ACTOR},
            UNIQUE (period, category));
        CREATE INDEX idx_coq_entries_period
            ON quality_cost_entries (incurred_on, category, status);
        CREATE INDEX idx_coq_entries_customer
            ON quality_cost_entries (customer_code, incurred_on);
        """,
    ),
    (
        46,
        f"""
        CREATE TABLE energy_budgets (
            {_ID_CODE}
            asset_kind TEXT NOT NULL, asset_code TEXT NOT NULL,
            period TEXT NOT NULL, budget_milli_kwh INTEGER NOT NULL,
            target_milli_kwh_per_tonne INTEGER,
            {_ACTOR},
            UNIQUE (asset_kind, asset_code, period));
        CREATE TABLE energy_reviews (
            {_ID_CODE}
            period TEXT NOT NULL, reviewer TEXT NOT NULL,
            reviewed_on TEXT NOT NULL, summary TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'open',
            {_ACTOR});
        CREATE TABLE energy_review_actions (
            {_ID_CODE}
            review_id INTEGER NOT NULL REFERENCES energy_reviews(id),
            title TEXT NOT NULL, owner TEXT NOT NULL DEFAULT '',
            due_on TEXT, status TEXT NOT NULL DEFAULT 'open',
            evidence TEXT NOT NULL DEFAULT '',
            saving_milli_kwh INTEGER,
            {_ACTOR});
        CREATE INDEX idx_energy_budgets_period ON energy_budgets (period, asset_code);
        CREATE INDEX idx_energy_actions_review
            ON energy_review_actions (review_id, status);
        """,
    ),
    (
        47,
        f"""
        CREATE TABLE supplier_development_plans (
            {_ID_CODE}
            supplier_id INTEGER NOT NULL REFERENCES suppliers(id),
            title TEXT NOT NULL, objective TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'draft',
            owner TEXT NOT NULL DEFAULT '', started_on TEXT, target_on TEXT,
            {_ACTOR});
        CREATE TABLE supplier_visits (
            {_ID_CODE}
            supplier_id INTEGER NOT NULL REFERENCES suppliers(id),
            visited_on TEXT NOT NULL, visitor TEXT NOT NULL,
            purpose TEXT NOT NULL, outcome TEXT NOT NULL,
            findings TEXT NOT NULL DEFAULT '', next_visit_on TEXT,
            {_ACTOR});
        CREATE TABLE supplier_improvement_projects (
            {_ID_CODE}
            supplier_id INTEGER NOT NULL REFERENCES suppliers(id),
            plan_id INTEGER REFERENCES supplier_development_plans(id),
            title TEXT NOT NULL, baseline TEXT NOT NULL DEFAULT '',
            target TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'open',
            owner TEXT NOT NULL DEFAULT '', due_on TEXT,
            result TEXT NOT NULL DEFAULT '', completed_on TEXT,
            {_ACTOR});
        CREATE TABLE supplier_phase_outs (
            {_ID_CODE}
            supplier_id INTEGER NOT NULL REFERENCES suppliers(id),
            reason TEXT NOT NULL, notice_on TEXT, last_order_on TEXT,
            replacement_supplier_code TEXT NOT NULL DEFAULT '',
            stock_cover_days INTEGER,
            status TEXT NOT NULL DEFAULT 'planned',
            notes TEXT NOT NULL DEFAULT '',
            {_ACTOR});
        CREATE INDEX idx_dev_plans_supplier
            ON supplier_development_plans (supplier_id, status);
        CREATE INDEX idx_supplier_visits_supplier ON supplier_visits (supplier_id, visited_on);
        CREATE INDEX idx_improvement_supplier
            ON supplier_improvement_projects (supplier_id, status);
        CREATE INDEX idx_phase_out_supplier ON supplier_phase_outs (supplier_id, status);
        """,
    ),
    (
        48,
        f"""
        CREATE TABLE charge_profiles (
            {_ID_CODE}
            part_number TEXT NOT NULL UNIQUE,
            charge_g_per_casting INTEGER NOT NULL,
            yield_bp INTEGER NOT NULL DEFAULT 10000,
            cores_per_casting INTEGER NOT NULL DEFAULT 0,
            {_ACTOR});
        CREATE TABLE charge_profile_lines (
            {_ID_CODE}
            profile_id INTEGER NOT NULL REFERENCES charge_profiles(id),
            material_kind TEXT NOT NULL, share_bp INTEGER NOT NULL,
            {_ACTOR},
            UNIQUE (profile_id, material_kind));
        CREATE TABLE mrp_runs (
            {_ID_CODE}
            horizon_days INTEGER NOT NULL, run_on TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'draft',
            notes TEXT NOT NULL DEFAULT '',
            {_ACTOR});
        CREATE TABLE mrp_requirements (
            {_ID_CODE}
            run_id INTEGER NOT NULL REFERENCES mrp_runs(id),
            kind TEXT NOT NULL, item_code TEXT NOT NULL,
            required_qty INTEGER NOT NULL, on_hand_qty INTEGER NOT NULL,
            shortage_qty INTEGER NOT NULL, suggested_qty INTEGER NOT NULL,
            need_by_on TEXT,
            {_ACTOR});
        CREATE INDEX idx_mrp_requirements_run ON mrp_requirements (run_id, kind);
        CREATE INDEX idx_charge_lines_profile ON charge_profile_lines (profile_id);
        """,
    ),
    (
        49,
        f"""
        CREATE TABLE capacity_resources (
            {_ID_CODE}
            resource_kind TEXT NOT NULL, asset_code TEXT NOT NULL DEFAULT '',
            hours_per_day INTEGER NOT NULL, days_per_week INTEGER NOT NULL,
            efficiency_bp INTEGER NOT NULL DEFAULT 10000,
            {_ACTOR});
        CREATE TABLE part_routings (
            {_ID_CODE}
            part_number TEXT NOT NULL, resource_kind TEXT NOT NULL,
            minutes_per_casting INTEGER NOT NULL,
            setup_minutes INTEGER NOT NULL DEFAULT 0,
            {_ACTOR},
            UNIQUE (part_number, resource_kind));
        CREATE TABLE capacity_scenarios (
            {_ID_CODE}
            name TEXT NOT NULL, horizon_days INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'draft',
            {_ACTOR});
        CREATE TABLE capacity_demands (
            {_ID_CODE}
            scenario_id INTEGER NOT NULL REFERENCES capacity_scenarios(id),
            part_number TEXT NOT NULL, quantity INTEGER NOT NULL,
            due_on TEXT,
            {_ACTOR});
        CREATE TABLE capacity_evaluations (
            {_ID_CODE}
            scenario_id INTEGER NOT NULL REFERENCES capacity_scenarios(id),
            resource_kind TEXT NOT NULL,
            required_minutes INTEGER NOT NULL,
            available_minutes INTEGER NOT NULL,
            utilisation_bp INTEGER NOT NULL,
            evaluated_on TEXT NOT NULL,
            {_ACTOR});
        CREATE INDEX idx_capacity_demands_scenario ON capacity_demands (scenario_id);
        CREATE INDEX idx_capacity_eval_scenario ON capacity_evaluations (scenario_id);
        CREATE INDEX idx_routings_part ON part_routings (part_number);
        """,
    ),
    (
        50,
        f"""
        CREATE TABLE customer_scorecards (
            {_ID_CODE}
            customer_id INTEGER NOT NULL REFERENCES customers(id),
            period TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'draft',
            published_on TEXT,
            {_ACTOR},
            UNIQUE (customer_id, period));
        CREATE TABLE scorecard_metrics (
            {_ID_CODE}
            scorecard_id INTEGER NOT NULL REFERENCES customer_scorecards(id),
            metric_kind TEXT NOT NULL, score_bp INTEGER NOT NULL,
            weight_bp INTEGER NOT NULL, note TEXT NOT NULL DEFAULT '',
            {_ACTOR},
            UNIQUE (scorecard_id, metric_kind));
        CREATE TABLE scorecard_actions (
            {_ID_CODE}
            scorecard_id INTEGER NOT NULL REFERENCES customer_scorecards(id),
            description TEXT NOT NULL, owner TEXT NOT NULL DEFAULT '',
            due_on TEXT, status TEXT NOT NULL DEFAULT 'open',
            evidence TEXT NOT NULL DEFAULT '',
            {_ACTOR});
        CREATE INDEX idx_scorecards_customer ON customer_scorecards (customer_id, period);
        CREATE INDEX idx_scorecard_metrics_card ON scorecard_metrics (scorecard_id);
        CREATE INDEX idx_scorecard_actions_card ON scorecard_actions (scorecard_id, status);
        """,
    ),
    (
        51,
        f"""
        CREATE TABLE warranty_claims (
            {_ID_CODE}
            customer_id INTEGER NOT NULL REFERENCES customers(id),
            part_number TEXT NOT NULL, failure_mode TEXT NOT NULL,
            quantity_claimed INTEGER NOT NULL,
            quantity_confirmed INTEGER NOT NULL DEFAULT 0,
            claim_cost_cents INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'open',
            heat_code TEXT NOT NULL DEFAULT '',
            reported_on TEXT NOT NULL, closed_on TEXT,
            resolution TEXT NOT NULL DEFAULT '',
            {_ACTOR});
        CREATE INDEX idx_warranty_customer ON warranty_claims (customer_id, status);
        CREATE INDEX idx_warranty_part ON warranty_claims (part_number, failure_mode);
        CREATE INDEX idx_warranty_reported ON warranty_claims (reported_on);
        """,
    ),
    (
        52,
        f"""
        CREATE TABLE containment_plans (
            {_ID_CODE}
            customer_id INTEGER NOT NULL REFERENCES customers(id),
            part_number TEXT NOT NULL, reason TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'active',
            started_on TEXT NOT NULL, review_on TEXT,
            exit_quantity INTEGER NOT NULL,
            exit_defect_bp INTEGER NOT NULL DEFAULT 0,
            exited_on TEXT, extension_reason TEXT NOT NULL DEFAULT '',
            {_ACTOR});
        CREATE TABLE containment_inspections (
            {_ID_CODE}
            plan_id INTEGER NOT NULL REFERENCES containment_plans(id),
            inspected_on TEXT NOT NULL,
            quantity_inspected INTEGER NOT NULL,
            defects_found INTEGER NOT NULL DEFAULT 0,
            escapes INTEGER NOT NULL DEFAULT 0,
            inspector TEXT NOT NULL DEFAULT '',
            {_ACTOR});
        CREATE INDEX idx_containment_customer ON containment_plans (customer_id, status);
        CREATE INDEX idx_containment_insp_plan ON containment_inspections (plan_id);
        """,
    ),
    (
        53,
        f"""
        CREATE TABLE shift_records (
            {_ID_CODE}
            asset_code TEXT NOT NULL, shift_on TEXT NOT NULL,
            planned_minutes INTEGER NOT NULL,
            ideal_cycle_seconds INTEGER NOT NULL,
            total_count INTEGER NOT NULL DEFAULT 0,
            good_count INTEGER NOT NULL DEFAULT 0,
            {_ACTOR});
        CREATE TABLE downtime_events (
            {_ID_CODE}
            asset_code TEXT NOT NULL, category TEXT NOT NULL,
            reason TEXT NOT NULL, started_at TEXT NOT NULL,
            ended_at TEXT, minutes INTEGER NOT NULL DEFAULT 0,
            note TEXT NOT NULL DEFAULT '',
            {_ACTOR});
        CREATE INDEX idx_shift_asset ON shift_records (asset_code, shift_on);
        CREATE INDEX idx_downtime_asset ON downtime_events (asset_code, started_at);
        """,
    ),
    (
        54,
        f"""
        CREATE TABLE lpa_schedules (
            {_ID_CODE}
            layer TEXT NOT NULL, area TEXT NOT NULL,
            frequency_days INTEGER NOT NULL,
            auditor_role TEXT NOT NULL DEFAULT '',
            next_due_on TEXT NOT NULL,
            last_completed_on TEXT,
            active INTEGER NOT NULL DEFAULT 1,
            {_ACTOR},
            UNIQUE (layer, area));
        CREATE TABLE lpa_questions (
            {_ID_CODE}
            layer TEXT NOT NULL, area TEXT NOT NULL DEFAULT '',
            question TEXT NOT NULL,
            active INTEGER NOT NULL DEFAULT 1,
            {_ACTOR});
        CREATE TABLE lpa_completions (
            {_ID_CODE}
            schedule_id INTEGER NOT NULL REFERENCES lpa_schedules(id),
            check_code TEXT NOT NULL DEFAULT '',
            completed_on TEXT NOT NULL, due_on TEXT NOT NULL,
            on_time INTEGER NOT NULL DEFAULT 1,
            {_ACTOR});
        CREATE INDEX idx_lpa_sched_due ON lpa_schedules (active, next_due_on);
        CREATE INDEX idx_lpa_questions_layer ON lpa_questions (layer, area, active);
        CREATE INDEX idx_lpa_completions_sched ON lpa_completions (schedule_id);
        """,
    ),
    (
        55,
        f"""
        CREATE TABLE ht_qualifications (
            {_ID_CODE}
            asset_code TEXT NOT NULL, cycle_type TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'qualified',
            qualified_on TEXT NOT NULL, expires_on TEXT NOT NULL,
            setpoint_c INTEGER NOT NULL,
            tolerance_c INTEGER NOT NULL,
            {_ACTOR},
            UNIQUE (asset_code, cycle_type));
        CREATE TABLE ht_surveys (
            {_ID_CODE}
            qualification_id INTEGER NOT NULL REFERENCES ht_qualifications(id),
            survey_kind TEXT NOT NULL, surveyed_on TEXT NOT NULL,
            setpoint_c INTEGER NOT NULL,
            measured_min_c INTEGER NOT NULL,
            measured_max_c INTEGER NOT NULL,
            result TEXT NOT NULL,
            surveyor TEXT NOT NULL DEFAULT '',
            {_ACTOR});
        CREATE INDEX idx_ht_qual_asset ON ht_qualifications (asset_code, status);
        CREATE INDEX idx_ht_surveys_qual ON ht_surveys (qualification_id, surveyed_on);
        """,
    ),
    (
        56,
        f"""
        CREATE TABLE lining_campaigns (
            {_ID_CODE}
            asset_kind TEXT NOT NULL, asset_code TEXT NOT NULL,
            material TEXT NOT NULL,
            installed_on TEXT NOT NULL, ended_on TEXT,
            rated_heats INTEGER NOT NULL,
            heats_at_install INTEGER NOT NULL DEFAULT 0,
            min_thickness_mm INTEGER NOT NULL,
            initial_thickness_mm INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'active',
            end_reason TEXT NOT NULL DEFAULT '',
            install_cost_cents INTEGER NOT NULL DEFAULT 0,
            {_ACTOR});
        CREATE TABLE lining_wear_checks (
            {_ID_CODE}
            campaign_id INTEGER NOT NULL REFERENCES lining_campaigns(id),
            zone TEXT NOT NULL, checked_on TEXT NOT NULL,
            thickness_mm INTEGER NOT NULL,
            heats_at_check INTEGER NOT NULL,
            inspector TEXT NOT NULL DEFAULT '',
            note TEXT NOT NULL DEFAULT '',
            {_ACTOR});
        CREATE TABLE lining_patches (
            {_ID_CODE}
            campaign_id INTEGER NOT NULL REFERENCES lining_campaigns(id),
            patch_kind TEXT NOT NULL, patched_on TEXT NOT NULL,
            zone TEXT NOT NULL,
            material_kg INTEGER NOT NULL DEFAULT 0,
            life_extension_heats INTEGER NOT NULL DEFAULT 0,
            cost_cents INTEGER NOT NULL DEFAULT 0,
            note TEXT NOT NULL DEFAULT '',
            {_ACTOR});
        CREATE INDEX idx_lining_campaign_asset
            ON lining_campaigns (asset_kind, asset_code, status);
        CREATE INDEX idx_lining_wear_campaign ON lining_wear_checks (campaign_id, zone);
        CREATE INDEX idx_lining_patches_campaign ON lining_patches (campaign_id);
        """,
    ),
    (
        57,
        f"""
        CREATE TABLE validation_protocols (
            {_ID_CODE}
            process_name TEXT NOT NULL,
            validation_kind TEXT NOT NULL,
            part_number TEXT NOT NULL DEFAULT '',
            asset_code TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'draft',
            approved_on TEXT, expires_on TEXT,
            approver TEXT NOT NULL DEFAULT '',
            supersedes_code TEXT NOT NULL DEFAULT '',
            {_ACTOR});
        CREATE TABLE validation_criteria (
            {_ID_CODE}
            protocol_id INTEGER NOT NULL REFERENCES validation_protocols(id),
            criterion_name TEXT NOT NULL,
            criterion_kind TEXT NOT NULL,
            limit_low INTEGER, limit_high INTEGER,
            unit TEXT NOT NULL DEFAULT '',
            {_ACTOR},
            UNIQUE (protocol_id, criterion_name));
        CREATE TABLE validation_runs (
            {_ID_CODE}
            protocol_id INTEGER NOT NULL REFERENCES validation_protocols(id),
            run_on TEXT NOT NULL,
            operator TEXT NOT NULL DEFAULT '',
            result TEXT NOT NULL,
            note TEXT NOT NULL DEFAULT '',
            {_ACTOR});
        CREATE TABLE validation_measurements (
            {_ID_CODE}
            run_id INTEGER NOT NULL REFERENCES validation_runs(id),
            criterion_name TEXT NOT NULL,
            measured_value INTEGER NOT NULL,
            passed INTEGER NOT NULL,
            {_ACTOR},
            UNIQUE (run_id, criterion_name));
        CREATE INDEX idx_validation_protocol_process
            ON validation_protocols (process_name, validation_kind, status);
        CREATE INDEX idx_validation_criteria_protocol
            ON validation_criteria (protocol_id);
        CREATE INDEX idx_validation_runs_protocol ON validation_runs (protocol_id);
        CREATE INDEX idx_validation_meas_run ON validation_measurements (run_id);
        """,
    ),
    (
        58,
        f"""
        CREATE TABLE shift_handovers (
            {_ID_CODE}
            shift_on TEXT NOT NULL,
            outgoing_shift TEXT NOT NULL,
            incoming_shift TEXT NOT NULL,
            outgoing_lead TEXT NOT NULL DEFAULT '',
            incoming_lead TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'open',
            acknowledged_on TEXT, closed_on TEXT,
            {_ACTOR},
            UNIQUE (shift_on, outgoing_shift, incoming_shift));
        CREATE TABLE handover_items (
            {_ID_CODE}
            handover_id INTEGER NOT NULL REFERENCES shift_handovers(id),
            area TEXT NOT NULL, severity TEXT NOT NULL DEFAULT 'info',
            title TEXT NOT NULL, detail TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'open',
            carried_to_code TEXT NOT NULL DEFAULT '',
            resolution TEXT NOT NULL DEFAULT '',
            {_ACTOR});
        CREATE INDEX idx_handovers_date ON shift_handovers (shift_on, status);
        CREATE INDEX idx_handover_items_handover
            ON handover_items (handover_id, status);
        """,
    ),
    (
        59,
        f"""
        CREATE TABLE emission_factors (
            {_ID_CODE}
            asset_kind TEXT NOT NULL,
            source_kind TEXT NOT NULL,
            factor_g_per_kwh INTEGER NOT NULL,
            effective_from TEXT NOT NULL,
            note TEXT NOT NULL DEFAULT '',
            {_ACTOR},
            UNIQUE (asset_kind, effective_from));
        CREATE TABLE carbon_targets (
            {_ID_CODE}
            period TEXT NOT NULL UNIQUE,
            target_kg_per_tonne INTEGER NOT NULL,
            note TEXT NOT NULL DEFAULT '',
            {_ACTOR});
        CREATE INDEX idx_emission_factors_source
            ON emission_factors (asset_kind, effective_from);
        """,
    ),
)

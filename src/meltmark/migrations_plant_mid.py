"""Plant-sequence migrations from 117: freight carriers,
core shooters, surveillance, tool crib, wax room and die
casting. Append-only; never edit a shipped migration."""

from meltmark import migrations_columns as columns
from meltmark.migrations_columns import ACTOR as _ACTOR
from meltmark.migrations_columns import ACTOR_CREATED as _ACTOR_CREATED
from meltmark.migrations_columns import ALLOY_CODE_DEFAULT as _ALLOY_CODE_DEFAULT
from meltmark.migrations_columns import CUSTOMER_CODE_DEFAULT as _CUSTOMER_CODE_DEFAULT
from meltmark.migrations_columns import ID_CODE as _ID_CODE
from meltmark.migrations_columns import LOCATION_DEFAULT as _LOCATION_DEFAULT
from meltmark.migrations_columns import NOTES_ACTOR_CREATED as _TAIL
from meltmark.migrations_columns import NOTES_COL as _NOTES_COL
from meltmark.migrations_columns import PART_NUMBER_DEFAULT as _PART_NUMBER_DEFAULT
from meltmark.migrations_columns import STATUS_ACTIVE as _STATUS_ACTIVE
from meltmark.migrations_columns import STATUS_AVAILABLE as _STATUS_AVAILABLE
from meltmark.migrations_columns import STATUS_IN_STOCK as _STATUS_IN_STOCK
from meltmark.migrations_columns import STATUS_OPEN_COL as _STATUS_OPEN_COL

PLANT_MID_MIGRATIONS: tuple[tuple[int, str], ...] = (
    (
        117,
        f"""
        CREATE TABLE carriers (
            {_ID_CODE}
            name TEXT NOT NULL,
            kind TEXT NOT NULL DEFAULT 'road',
            payment_terms_days INTEGER NOT NULL DEFAULT 30,
            insurance_limit_cents INTEGER NOT NULL DEFAULT 0,
            {_STATUS_ACTIVE}
            {_NOTES_COL}
            {_ACTOR});
        CREATE TABLE freight_bookings (
            {_ID_CODE}
            carrier_id INTEGER NOT NULL REFERENCES carriers(id),
            origin TEXT NOT NULL,
            destination TEXT NOT NULL,
            weight_kg INTEGER NOT NULL,
            quoted_cents INTEGER NOT NULL,
            invoiced_cents INTEGER,
            status TEXT NOT NULL DEFAULT 'booked',
            booked_on TEXT NOT NULL,
            promised_on TEXT,
            delivered_on TEXT,
            {_NOTES_COL}
            {_ACTOR});
        CREATE TABLE freight_claims (
            {_ID_CODE}
            booking_id INTEGER NOT NULL REFERENCES freight_bookings(id),
            kind TEXT NOT NULL,
            claimed_cents INTEGER NOT NULL,
            recovered_cents INTEGER,
            {_STATUS_OPEN_COL}
            {columns.OPENED_ON}
            settled_on TEXT,
            {_NOTES_COL}
            {_ACTOR});
        CREATE INDEX idx_carriers_status ON carriers (status, kind);
        CREATE INDEX idx_freight_bookings_carrier
            ON freight_bookings (carrier_id, status);
        CREATE INDEX idx_freight_claims_booking
            ON freight_claims (booking_id, status);
        """,
    ),
    (
        118,
        f"""
        CREATE TABLE core_shooters (
            {_ID_CODE}
            name TEXT NOT NULL,
            kind TEXT NOT NULL DEFAULT 'cold_box',
            amine_limit_milli_ppm INTEGER NOT NULL DEFAULT 0,
            {_STATUS_AVAILABLE}
            {_NOTES_COL}
            {_ACTOR});
        CREATE TABLE shooter_shots (
            {_ID_CODE}
            shooter_id INTEGER NOT NULL REFERENCES core_shooters(id),
            core_box TEXT NOT NULL,
            {_PART_NUMBER_DEFAULT}
            sand_kg INTEGER NOT NULL,
            amine_ml INTEGER NOT NULL DEFAULT 0,
            cure_seconds INTEGER NOT NULL DEFAULT 0,
            good_cores INTEGER NOT NULL,
            scrap_cores INTEGER NOT NULL DEFAULT 0,
            shot_on TEXT NOT NULL,
            {_NOTES_COL}
            {_ACTOR});
        CREATE TABLE scrubber_readings (
            {_ID_CODE}
            shooter_id INTEGER NOT NULL REFERENCES core_shooters(id),
            read_on TEXT NOT NULL,
            amine_milli_ppm INTEGER NOT NULL,
            verdict TEXT NOT NULL,
            {_NOTES_COL}
            {_ACTOR});
        CREATE INDEX idx_core_shooters_status
            ON core_shooters (status, kind);
        CREATE INDEX idx_shooter_shots_shooter
            ON shooter_shots (shooter_id, shot_on);
        CREATE INDEX idx_scrubber_readings_shooter
            ON scrubber_readings (shooter_id, read_on);
        """,
    ),
    (
        119,
        f"""
        CREATE TABLE surveillance_programmes (
            {_ID_CODE}
            name TEXT NOT NULL,
            kind TEXT NOT NULL,
            interval_days INTEGER NOT NULL DEFAULT 365,
            {_STATUS_ACTIVE}
            {_NOTES_COL}
            {_ACTOR});
        CREATE TABLE surveillance_enrolments (
            {_ID_CODE}
            programme_id INTEGER NOT NULL
                REFERENCES surveillance_programmes(id),
            employee_code TEXT NOT NULL,
            enrolled_on TEXT NOT NULL,
            {_STATUS_ACTIVE}
            {_NOTES_COL}
            {_ACTOR});
        CREATE TABLE surveillance_tests (
            {_ID_CODE}
            enrolment_id INTEGER NOT NULL
                REFERENCES surveillance_enrolments(id),
            {columns.TESTED_ON}
            result TEXT NOT NULL,
            next_due_on TEXT,
            {_NOTES_COL}
            {_ACTOR});
        CREATE TABLE surveillance_referrals (
            {_ID_CODE}
            test_id INTEGER NOT NULL REFERENCES surveillance_tests(id),
            {columns.OPENED_ON}
            due_on TEXT,
            {_STATUS_OPEN_COL}
            closed_on TEXT,
            {_NOTES_COL}
            {_ACTOR});
        CREATE INDEX idx_surveillance_programmes_kind
            ON surveillance_programmes (kind, status);
        CREATE INDEX idx_surveillance_enrolments_programme
            ON surveillance_enrolments (programme_id, status);
        CREATE INDEX idx_surveillance_tests_enrolment
            ON surveillance_tests (enrolment_id, tested_on);
        CREATE INDEX idx_surveillance_referrals_status
            ON surveillance_referrals (status, due_on);
        """,
    ),
    (
        120,
        f"""
        CREATE TABLE crib_items (
            {_ID_CODE}
            name TEXT NOT NULL,
            kind TEXT NOT NULL DEFAULT 'hand_tool',
            {_LOCATION_DEFAULT}
            replacement_cents INTEGER NOT NULL DEFAULT 0,
            {_STATUS_AVAILABLE}
            {_NOTES_COL}
            {_ACTOR});
        CREATE TABLE crib_issues (
            {_ID_CODE}
            item_id INTEGER NOT NULL REFERENCES crib_items(id),
            issued_to TEXT NOT NULL,
            job_ref TEXT NOT NULL DEFAULT '',
            issued_on TEXT NOT NULL,
            due_on TEXT,
            returned_on TEXT,
            condition TEXT,
            {_NOTES_COL}
            {_ACTOR});
        CREATE INDEX idx_crib_items_status ON crib_items (status, kind);
        CREATE INDEX idx_crib_issues_item
            ON crib_issues (item_id, issued_on);
        CREATE INDEX idx_crib_issues_due
            ON crib_issues (due_on, returned_on);
        """,
    ),
    (
        121,
        f"""
        CREATE TABLE wax_injectors (
            {_ID_CODE}
            name TEXT NOT NULL,
            temp_min_c INTEGER NOT NULL DEFAULT 0,
            temp_max_c INTEGER NOT NULL DEFAULT 0,
            {_STATUS_AVAILABLE}
            {_NOTES_COL}
            {_ACTOR});
        CREATE TABLE wax_batches (
            {_ID_CODE}
            kind TEXT NOT NULL DEFAULT 'virgin',
            kg INTEGER NOT NULL,
            ash_bp INTEGER NOT NULL DEFAULT 0,
            received_on TEXT NOT NULL,
            {_STATUS_AVAILABLE}
            {_NOTES_COL}
            {_ACTOR});
        CREATE TABLE wax_injections (
            {_ID_CODE}
            injector_id INTEGER NOT NULL REFERENCES wax_injectors(id),
            batch_id INTEGER NOT NULL REFERENCES wax_batches(id),
            {_PART_NUMBER_DEFAULT}
            {columns.TEMP_C}
            good_patterns INTEGER NOT NULL,
            scrap_patterns INTEGER NOT NULL DEFAULT 0,
            wax_kg INTEGER NOT NULL DEFAULT 0,
            injected_on TEXT NOT NULL,
            {_NOTES_COL}
            {_ACTOR});
        CREATE INDEX idx_wax_injectors_status
            ON wax_injectors (status);
        CREATE INDEX idx_wax_batches_status
            ON wax_batches (status, kind);
        CREATE INDEX idx_wax_injections_injector
            ON wax_injections (injector_id, injected_on);
        """,
    ),
    (
        122,
        f"""
        CREATE TABLE die_cells (
            {_ID_CODE}
            name TEXT NOT NULL,
            clamp_tonnes INTEGER NOT NULL DEFAULT 0,
            {_STATUS_AVAILABLE}
            {_NOTES_COL}
            {_ACTOR});
        CREATE TABLE casting_dies (
            {_ID_CODE}
            {_PART_NUMBER_DEFAULT}
            cavities INTEGER NOT NULL DEFAULT 1,
            service_interval_shots INTEGER NOT NULL DEFAULT 0,
            shots_since_service INTEGER NOT NULL DEFAULT 0,
            {_STATUS_AVAILABLE}
            {_NOTES_COL}
            {_ACTOR});
        CREATE TABLE die_casting_runs (
            {_ID_CODE}
            cell_id INTEGER NOT NULL REFERENCES die_cells(id),
            die_id INTEGER NOT NULL REFERENCES casting_dies(id),
            {_ALLOY_CODE_DEFAULT}
            shots INTEGER NOT NULL,
            good_castings INTEGER NOT NULL,
            scrap_castings INTEGER NOT NULL DEFAULT 0,
            cycle_seconds INTEGER NOT NULL DEFAULT 0,
            die_temp_c INTEGER NOT NULL DEFAULT 0,
            run_on TEXT NOT NULL,
            {_NOTES_COL}
            {_ACTOR});
        CREATE INDEX idx_die_cells_status ON die_cells (status);
        CREATE INDEX idx_casting_dies_status
            ON casting_dies (status);
        CREATE INDEX idx_die_casting_runs_cell
            ON die_casting_runs (cell_id, run_on);
        CREATE INDEX idx_die_casting_runs_die
            ON die_casting_runs (die_id, run_on);
        """,
    ),
    (
        123,
        f"""
        CREATE TABLE grind_wheels (
            {_ID_CODE}
            kind TEXT NOT NULL,
            diameter_mm INTEGER NOT NULL DEFAULT 0,
            discard_mm INTEGER NOT NULL DEFAULT 0,
            max_rpm INTEGER NOT NULL DEFAULT 0,
            {_STATUS_IN_STOCK}
            {_TAIL}
        );
        CREATE TABLE grind_events (
            {_ID_CODE}
            wheel_id INTEGER NOT NULL REFERENCES grind_wheels (id),
            event_kind TEXT NOT NULL,
            diameter_mm INTEGER NOT NULL DEFAULT 0,
            verdict TEXT NOT NULL DEFAULT '',
            machine_code TEXT NOT NULL DEFAULT '',
            event_on TEXT NOT NULL,
            {_TAIL}
        );
        CREATE INDEX idx_grind_wheels_status
            ON grind_wheels (status);
        CREATE INDEX idx_grind_events_wheel
            ON grind_events (wheel_id, event_on);
        """,
    ),
    (
        124,
        f"""
        CREATE TABLE returnable_types (
            {_ID_CODE}
            kind TEXT NOT NULL,
            deposit_cents INTEGER NOT NULL DEFAULT 0,
            owned INTEGER NOT NULL DEFAULT 0,
            {_TAIL}
        );
        CREATE TABLE returnable_movements (
            {_ID_CODE}
            type_id INTEGER NOT NULL REFERENCES returnable_types (id),
            movement TEXT NOT NULL,
            {columns.QUANTITY}
            {_CUSTOMER_CODE_DEFAULT}
            moved_on TEXT NOT NULL,
            {_TAIL}
        );
        CREATE INDEX idx_returnable_movements_type
            ON returnable_movements (type_id, moved_on);
        """,
    ),
    (
        125,
        f"""
        CREATE TABLE site_passes (
            {_ID_CODE}
            kind TEXT NOT NULL,
            person_name TEXT NOT NULL,
            company TEXT NOT NULL DEFAULT '',
            host_code TEXT NOT NULL DEFAULT '',
            induction_on TEXT,
            expires_on TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'issued',
            {_TAIL}
        );
        CREATE TABLE pass_events (
            {_ID_CODE}
            pass_id INTEGER NOT NULL REFERENCES site_passes (id),
            event_kind TEXT NOT NULL,
            event_on TEXT NOT NULL,
            {_TAIL}
        );
        CREATE INDEX idx_site_passes_status
            ON site_passes (status, expires_on);
        CREATE INDEX idx_pass_events_pass
            ON pass_events (pass_id, event_on);
        """,
    ),
    (
        126,
        f"""
        CREATE TABLE climate_zones (
            {_ID_CODE}
            name TEXT NOT NULL,
            humidity_min_bp INTEGER NOT NULL DEFAULT 4000,
            humidity_max_bp INTEGER NOT NULL DEFAULT 6000,
            temp_min_c INTEGER NOT NULL DEFAULT 10,
            temp_max_c INTEGER NOT NULL DEFAULT 25,
            reading_interval_days INTEGER NOT NULL DEFAULT 7,
            {_TAIL}
        );
        CREATE TABLE climate_readings (
            {_ID_CODE}
            zone_id INTEGER NOT NULL REFERENCES climate_zones (id),
            humidity_bp INTEGER NOT NULL,
            {columns.TEMP_C}
            verdict TEXT NOT NULL,
            read_on TEXT NOT NULL,
            {_TAIL}
        );
        CREATE INDEX idx_climate_readings_zone
            ON climate_readings (zone_id, read_on);
        """,
    ),
    (
        127,
        f"""
        CREATE TABLE brick_batches (
            {_ID_CODE}
            kind TEXT NOT NULL,
            shape TEXT NOT NULL DEFAULT '',
            quantity INTEGER NOT NULL DEFAULT 0,
            reorder_level INTEGER NOT NULL DEFAULT 0,
            received_on TEXT NOT NULL,
            dried_on TEXT,
            {_TAIL}
        );
        CREATE TABLE brick_issues (
            {_ID_CODE}
            batch_id INTEGER NOT NULL REFERENCES brick_batches (id),
            {columns.QUANTITY}
            job_code TEXT NOT NULL DEFAULT '',
            issued_on TEXT NOT NULL,
            {_TAIL}
        );
        CREATE INDEX idx_brick_issues_batch
            ON brick_issues (batch_id, issued_on);
        """,
    ),
    (
        128,
        f"""
        CREATE TABLE paint_booths (
            {_ID_CODE}
            name TEXT NOT NULL,
            design_velocity_milli INTEGER NOT NULL DEFAULT 500,
            max_pressure_pa INTEGER NOT NULL DEFAULT 250,
            status TEXT NOT NULL DEFAULT 'running',
            {_TAIL}
        );
        CREATE TABLE booth_readings (
            {_ID_CODE}
            booth_id INTEGER NOT NULL REFERENCES paint_booths (id),
            velocity_milli INTEGER NOT NULL,
            pressure_pa INTEGER NOT NULL,
            verdict TEXT NOT NULL,
            read_on TEXT NOT NULL,
            {_TAIL}
        );
        CREATE TABLE booth_filter_changes (
            {_ID_CODE}
            booth_id INTEGER NOT NULL REFERENCES paint_booths (id),
            filter_kind TEXT NOT NULL DEFAULT '',
            {columns.COST_CENTS}
            changed_on TEXT NOT NULL,
            {_TAIL}
        );
        CREATE INDEX idx_booth_readings_booth
            ON booth_readings (booth_id, read_on);
        CREATE INDEX idx_booth_filters_booth
            ON booth_filter_changes (booth_id, changed_on);
        """,
    ),
    (
        129,
        f"""
        CREATE TABLE import_runs (
            {_ID_CODE}
            bundle_sha256 TEXT NOT NULL,
            bundle_version INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'complete',
            imported_rows INTEGER NOT NULL DEFAULT 0,
            error_rows INTEGER NOT NULL DEFAULT 0,
            section_count INTEGER NOT NULL DEFAULT 0,
            {_ACTOR_CREATED}
        );
        CREATE INDEX idx_import_runs_hash
            ON import_runs (bundle_sha256, status);
        CREATE INDEX idx_import_runs_created
            ON import_runs (created_at, code);
        """,
    ),
)

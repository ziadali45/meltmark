"""Append-only schema migrations continuing the growth
sequence. Never edit a shipped migration."""

_ID_CODE = "id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,"
_ACTOR = "actor TEXT NOT NULL, created_at TEXT NOT NULL"
_NOTES_COL = "notes TEXT NOT NULL DEFAULT '',"

GROWTH_TAIL_MIGRATIONS: tuple[tuple[int, str], ...] = (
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

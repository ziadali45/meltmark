"""Bundle import for finishing and dispatch sections, restored
by business code. Consolidated from the single-domain import
modules so the shared header and field shorthands live once."""

from meltmark import specs
from meltmark.bundle_rows import ACTOR_FIELD as _ACTOR
from meltmark.bundle_rows import CODE_FIELD as _CODE
from meltmark.bundle_rows import NOTES_FIELD as _NOTES
from meltmark.bundle_rows import Handler, recorded_section

# Dispatch yard: bays, loadings with derived weight/restraint
# verdicts, and bay checks.
DISPATCH_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "dispatch_bays",
        "dispatch_bay",
        (
            _CODE,
            ("name", "text"),
            ("status", "member", specs.BAY_STATUSES, "open"),
            ("weight_limit_kg", "int"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "loadings",
        "loading",
        (
            _CODE,
            ("bay_id", "ref", "dispatch_bay", "bay_code"),
            ("vehicle_ref", "text"),
            ("loaded_on", "text"),
            ("weight_kg", "int"),
            ("quantity", "int0"),
            ("restraint", "member", specs.RESTRAINT_RESULTS, None),
            ("verdict", "member", specs.LOADING_VERDICTS, None),
            _ACTOR,
        ),
    ),
    recorded_section(
        "bay_checks",
        "bay_check",
        (
            _CODE,
            ("bay_id", "ref", "dispatch_bay", "bay_code"),
            ("checked_on", "text"),
            ("result", "member", specs.RESTRAINT_RESULTS, None),
            _NOTES,
            _ACTOR,
        ),
    ),
)

# Sand reclamation: reclaimers, batches with derived
# recovery/LOI verdicts, and energy use.
RECLAIM_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "reclaimers",
        "reclaimer",
        (
            _CODE,
            ("name", "text"),
            ("kind", "member", specs.RECLAIMER_KINDS, None),
            ("status", "member", specs.RECLAIMER_STATUSES, "standby"),
            ("capacity_kg_per_hour", "int"),
            ("recovery_min_bp", "int"),
            ("loi_max_bp", "int"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "reclaim_batches",
        "reclaim_batch",
        (
            _CODE,
            ("reclaimer_id", "ref", "reclaimer", "reclaimer_code"),
            ("run_on", "text"),
            ("input_kg", "int"),
            ("output_kg", "int"),
            ("loi_bp", "int0"),
            ("verdict", "member", specs.RECLAIM_VERDICTS, None),
            _ACTOR,
        ),
    ),
    recorded_section(
        "reclaim_energy",
        "reclaim_energy",
        (
            _CODE,
            ("reclaimer_id", "ref", "reclaimer", "reclaimer_code"),
            ("used_on", "text"),
            ("kwh_milli", "int"),
            ("cost_cents", "int0"),
            _NOTES,
            _ACTOR,
        ),
    ),
)

# Shakeout lines: lines, runs with derived temperature/cooling
# verdicts, and sand returns.
SHAKEOUT_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "shakeout_lines",
        "shakeout_line",
        (
            _CODE,
            ("name", "text"),
            ("status", "member", specs.SHAKEOUT_LINE_STATUSES, "standby"),
            ("temp_max_c", "int"),
            ("cooling_min_minutes", "int0"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "shakeout_runs",
        "shakeout_run",
        (
            _CODE,
            ("line_id", "ref", "shakeout_line", "line_code"),
            ("part_number", "text"),
            ("quantity", "int"),
            ("run_on", "text"),
            ("temp_c", "int"),
            ("cooling_minutes", "int0"),
            ("verdict", "member", specs.SHAKEOUT_VERDICTS, None),
            _ACTOR,
        ),
    ),
    recorded_section(
        "sand_returns",
        "sand_return",
        (
            _CODE,
            ("line_id", "ref", "shakeout_line", "line_code"),
            ("returned_on", "text"),
            ("kg", "int"),
            _NOTES,
            _ACTOR,
        ),
    ),
)

# Core storage: stores, batches with shelf-life status, and
# humidity readings.
CORE_STORE_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "core_stores",
        "core_store",
        (
            _CODE,
            ("name", "text"),
            ("status", "member", specs.CORE_STORE_STATUSES, "open"),
            ("humidity_max_bp", "int"),
            ("shelf_life_days", "int"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "core_batches",
        "core_batch",
        (
            _CODE,
            ("store_id", "ref", "core_store", "store_code"),
            ("part_number", "text"),
            ("quantity", "int"),
            ("stored_on", "text"),
            ("status", "member", specs.CORE_BATCH_STATUSES, "stored"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "core_store_readings",
        "core_store_reading",
        (
            _CODE,
            ("store_id", "ref", "core_store", "store_code"),
            ("read_on", "text"),
            ("humidity_bp", "int"),
            ("temperature_c", "int0"),
            ("verdict", "member", specs.CORE_STORAGE_VERDICTS, None),
            _ACTOR,
        ),
    ),
)

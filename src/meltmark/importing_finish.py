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

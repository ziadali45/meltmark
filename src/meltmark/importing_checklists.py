"""Bundle import for checklist inspection sections: dust-collector
and forklift inspections, restored by business code."""

from meltmark import specs
from meltmark.bundle_rows import ACTOR_FIELD as _ACTOR
from meltmark.bundle_rows import CODE_FIELD as _CODE
from meltmark.bundle_rows import NOTES_FIELD as _NOTES
from meltmark.bundle_rows import Handler, recorded_section

DUST_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "dust_inspections",
        "dust_inspection",
        (
            _CODE,
            ("unit", "text"),
            ("area", "text0"),
            ("inspected_on", "text"),
            ("differential_pressure_pa", "int"),
            ("inlet_temp_c", "opt_int"),
            ("status", "member", specs.DUST_STATUSES, "open"),
            ("verdict", "opt_member", specs.COLLECTOR_VERDICTS),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "dust_findings",
        "dust_finding",
        (
            _CODE,
            ("inspection_id", "ref", "dust_inspection", "inspection_code"),
            ("component", "member", specs.COLLECTOR_COMPONENTS, None),
            ("condition", "member", specs.COLLECTOR_CONDITIONS, None),
            ("note", "text0"),
            _ACTOR,
        ),
    ),
)


FORKLIFT_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "forklift_inspections",
        "forklift_inspection",
        (
            _CODE,
            ("truck", "text"),
            ("operator", "text"),
            ("inspected_on", "text"),
            ("shift", "text0"),
            ("hour_meter", "opt_int"),
            ("status", "member", specs.FORKLIFT_STATUSES, "open"),
            ("verdict", "opt_member", specs.FORKLIFT_VERDICTS),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "forklift_findings",
        "forklift_finding",
        (
            _CODE,
            ("inspection_id", "ref", "forklift_inspection", "inspection_code"),
            ("component", "member", specs.FORKLIFT_COMPONENTS, None),
            ("condition", "member", specs.FORKLIFT_CONDITIONS, None),
            ("note", "text0"),
            _ACTOR,
        ),
    ),
)

"""Bundle import for checklist and approval sections: dust-collector
and forklift inspections, measurement-system studies and PPAP
submissions, restored by business code. Recorded verdicts and
dispositions restore as recorded."""

from meltmark import specs
from meltmark.bundle_rows import ACTOR_FIELD as _ACTOR
from meltmark.bundle_rows import CODE_FIELD as _CODE
from meltmark.bundle_rows import NOTES_FIELD as _NOTES
from meltmark.bundle_rows import PART_FIELD as _PART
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

MSA_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "msa_studies",
        "msa_study",
        (
            _CODE,
            ("instrument_code", "text"),
            ("characteristic", "text"),
            ("kind", "member", specs.MSA_STUDY_KINDS, "gage_rr"),
            ("tolerance_milli", "int"),
            ("unit", "text0"),
            ("studied_on", "text"),
            ("status", "text0"),
            ("verdict", "text0"),
            ("grr_bp", "opt_int"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "msa_readings",
        "msa_reading",
        (
            _CODE,
            ("study_id", "ref", "msa_study", "study_code"),
            ("part_ref", "text"),
            ("operator", "text"),
            ("trial", "int"),
            ("reading_milli", "int"),
            _ACTOR,
        ),
    ),
)

PPAP_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "ppap_submissions",
        "ppap_submission",
        (
            _CODE,
            _PART,
            ("revision", "text0"),
            ("customer_code", "text"),
            ("level", "int"),
            ("reason", "text0"),
            ("submitted_on", "text0"),
            ("disposition", "member", specs.PPAP_STATUSES, "draft"),
            ("disposition_by", "text0"),
            ("disposition_on", "text0"),
            ("interim_until", "text0"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "ppap_elements",
        "ppap_element",
        (
            _CODE,
            ("submission_id", "ref", "ppap_submission", "submission_code"),
            ("element", "member", specs.PPAP_ELEMENTS, None),
            ("status", "text0"),
            ("reference", "text0"),
            _NOTES,
            _ACTOR,
        ),
    ),
)

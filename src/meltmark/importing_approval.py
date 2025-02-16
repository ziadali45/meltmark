"""Bundle import for approval sections: measurement-system studies
with readings, and PPAP submissions with their elements. Recorded
verdicts and dispositions restore as recorded."""

from meltmark import specs
from meltmark.bundle_rows import ACTOR_FIELD as _ACTOR
from meltmark.bundle_rows import CODE_FIELD as _CODE
from meltmark.bundle_rows import NOTES_FIELD as _NOTES
from meltmark.bundle_rows import PART_FIELD as _PART
from meltmark.bundle_rows import Handler, recorded_section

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

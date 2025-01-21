"""Bundle import for first-article inspection sections: the
inspection header with its disposition, then the measured
dimensions against their nominal and tolerance."""

from meltmark import specs
from meltmark.bundle_rows import ACTOR_FIELD as _ACTOR
from meltmark.bundle_rows import CODE_FIELD as _CODE
from meltmark.bundle_rows import Handler, recorded_section

FAI_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "first_article_inspections",
        "first_article_inspection",
        (
            _CODE,
            ("part_number", "text"),
            ("tooling_id", "opt_ref", "tooling", "tooling_code"),
            ("reason", "member", specs.FAI_REASONS, None),
            ("disposition", "member", specs.FAI_DISPOSITIONS, "open"),
            ("disposition_by", "text0"),
            ("disposition_on", "opt_text"),
            ("notes", "text0"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "fai_dimensions",
        "fai_dimension",
        (
            _CODE,
            ("fai_id", "ref", "first_article_inspection", "fai_code"),
            (
                "characteristic_id",
                "opt_ref",
                "special_characteristic",
                "characteristic_code",
            ),
            ("name", "text"),
            ("nominal_um", "int"),
            ("tolerance_um", "int"),
            ("measured_um", "opt_int"),
            _ACTOR,
        ),
    ),
)

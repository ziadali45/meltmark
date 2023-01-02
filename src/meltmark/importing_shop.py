"""Bundle import for pattern shop, core shop, campaigns, SPC, cycle
counts and cost sections. Recorded state is restored by business code
without re-applying effects: a failed inspection's maintenance status,
a count adjustment's inventory change and a campaign's lining wear are
already recorded on the rows they touched."""

from meltmark import specs
from meltmark.bundle_rows import Handler, recorded_handler

PATTERN_SECTIONS: tuple[tuple[str, Handler], ...] = (
    (
        "tooling_profiles",
        recorded_handler(
            "tooling_profiles",
            "tooling_profile",
            (
                ("tooling_id", "ref", "tooling", "tooling_code"),
                ("storage_location", "text0"),
                ("purchase_cost_cents", "int0"),
                ("expected_castings", "opt_int"),
                ("acquired_on", "opt_text"),
                ("notes", "text0"),
            ),
            audit_field="tooling_code",
            created=False,
        ),
    ),
    (
        "tooling_inspections",
        recorded_handler(
            "tooling_inspections",
            "tooling_inspection",
            (
                ("code", "text"),
                ("tooling_id", "ref", "tooling", "tooling_code"),
                ("kind", "member", specs.TOOLING_INSPECTION_KINDS, None),
                ("result", "member", specs.TOOLING_INSPECTION_RESULTS, None),
                ("inspected_on", "text"),
                ("next_due_on", "opt_text"),
                ("inspector", "text0"),
                ("notes", "text0"),
            ),
        ),
    ),
    (
        "tooling_repairs",
        recorded_handler(
            "tooling_repairs",
            "tooling_repair",
            (
                ("code", "text"),
                ("tooling_id", "ref", "tooling", "tooling_code"),
                ("description", "text"),
                ("cost_cents", "int0"),
                ("status", "member", specs.TOOLING_REPAIR_STATUSES, "open"),
                ("started_on", "text"),
                ("completed_on", "opt_text"),
                ("vendor", "text0"),
            ),
        ),
    ),
    (
        "tooling_dimensions",
        recorded_handler(
            "tooling_dimensions",
            "tooling_dimension",
            (
                ("tooling_id", "ref", "tooling", "tooling_code"),
                ("name", "text"),
                ("nominal_um", "int"),
                ("tolerance_um", "int"),
            ),
            nested_specs=(
                (
                    "readings",
                    "tooling_dimension_reading",
                    "dimension_id",
                    (
                        ("code", "text"),
                        ("measured_um", "int"),
                        ("verdict", "member", ("pass", "fail"), None),
                        ("actor", "text"),
                        ("measured_on", "text"),
                    ),
                ),
            ),
            created=False,
            audit_field="tooling_code",
        ),
    ),
    (
        "tooling_usage",
        recorded_handler(
            "tooling_usage",
            "tooling_usage",
            (
                ("code", "text"),
                ("tooling_id", "ref", "tooling", "tooling_code"),
                ("mold_id", "opt_ref", "mold", "mold_code"),
                ("castings", "int"),
                ("used_on", "text"),
                ("actor", "text"),
                ("notes", "text0"),
            ),
        ),
    ),
)

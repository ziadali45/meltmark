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
                ("expected_castings", "int0"),
                ("inspection_interval_days", "int0"),
                ("retired_reason", "opt_member", specs.TOOLING_RETIREMENT_REASONS),
            ),
            audit_field="tooling_code",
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
                ("notes", "text0"),
                ("actor", "text"),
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
                ("status", "member", specs.TOOLING_REPAIR_STATUSES, "open"),
                ("cost_cents", "int0"),
                ("opened_on", "text"),
                ("finished_on", "opt_text"),
                ("returned_to_service", "int0"),
                ("actor", "text"),
            ),
        ),
    ),
    (
        "tooling_dimensions",
        recorded_handler(
            "tooling_dimensions",
            "tooling_dimension",
            (
                ("code", "text"),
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
                ("castings", "int"),
                ("used_on", "text"),
                ("actor", "text"),
                ("notes", "text0"),
            ),
        ),
    ),
)

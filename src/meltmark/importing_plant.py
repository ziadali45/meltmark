"""Bundle import for the plant-floor sections added after the
growth sections, restored by business code."""

from meltmark import specs
from meltmark.bundle_rows import ACTOR_FIELD as _ACTOR
from meltmark.bundle_rows import CODE_FIELD as _CODE
from meltmark.bundle_rows import NOTES_FIELD as _NOTES
from meltmark.bundle_rows import PART_FIELD as _PART
from meltmark.bundle_rows import Handler, recorded_section

SIMULATION_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "simulation_runs",
        "simulation_run",
        (
            _CODE,
            _PART,
            ("alloy_code", "text"),
            ("software", "text0"),
            ("mesh_elements", "int0"),
            ("pouring_temp_c", "int"),
            ("mould_temp_c", "int"),
            ("predicted_shrinkage_bp", "int"),
            ("predicted_porosity_bp", "int"),
            ("status", "member", specs.SIMULATION_STATUSES, "draft"),
            ("run_on", "text"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "simulation_findings",
        "simulation_finding",
        (
            _CODE,
            ("run_id", "ref", "simulation_run", "run_code"),
            ("kind", "member", specs.SIMULATION_FINDING_KINDS, None),
            ("location", "text0"),
            ("severity_bp", "int"),
            ("disposition", "member", specs.SIMULATION_DISPOSITIONS, "open"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "simulation_actuals",
        "simulation_actual",
        (
            _CODE,
            ("run_id", "ref", "simulation_run", "run_code"),
            ("lot_code", "text0"),
            ("quantity", "int"),
            ("scrap_quantity", "int0"),
            ("actual_porosity_bp", "int"),
            ("porosity_error_bp", "int"),
            ("verdict", "member", specs.SIMULATION_VERDICTS, None),
            ("compared_on", "text"),
            _ACTOR,
        ),
    ),
)

PLANT_SECTIONS: tuple[tuple[str, Handler], ...] = (*SIMULATION_SECTIONS,)

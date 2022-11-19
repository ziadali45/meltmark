"""Bundle import for sand, lab, crew, safety and returns sections.

Recorded state is restored by business code without re-applying effects:
sand stock already reflects its events and consumption, labour cost
already reflects overtime, and a return's credit note is restored as the
credit_notes section recorded it, then linked here."""

from meltmark import specs
from meltmark.bundle_rows import Handler, recorded_handler

DEPTH_SECTIONS: tuple[tuple[str, Handler], ...] = (
    (
        "sand_batches",
        recorded_handler(
            "sand_batches",
            "sand_batch",
            (
                ("code", "text"),
                ("name", "text"),
                ("kind", "member", specs.SAND_KINDS, None),
                ("status", "member", specs.SAND_BATCH_STATUSES, "active"),
                ("stock_g", "int0"),
                ("cost_cents_per_kg", "int0"),
                ("moisture_min_bp", "int"),
                ("moisture_max_bp", "int"),
                ("permeability_min", "int"),
                ("permeability_max", "int"),
                ("green_strength_min_dkpa", "int"),
                ("green_strength_max_dkpa", "int"),
                ("clay_min_bp", "int"),
                ("clay_max_bp", "int"),
            ),
        ),
    ),
    (
        "sand_tests",
        recorded_handler(
            "sand_tests",
            "sand_test",
            (
                ("code", "text"),
                ("batch_id", "ref", "sand_batch", "batch_code"),
                ("moisture_bp", "int"),
                ("permeability", "int"),
                ("green_strength_dkpa", "int"),
                ("clay_bp", "int"),
                ("verdict", "member", specs.SAND_VERDICTS, None),
                ("tested_at", "text"),
                ("actor", "text"),
                ("notes", "text0"),
            ),
        ),
    ),
    (
        "sand_events",
        recorded_handler(
            "sand_events",
            "sand_event",
            (
                ("code", "text"),
                ("batch_id", "ref", "sand_batch", "batch_code"),
                ("kind", "member", specs.SAND_EVENT_KINDS, None),
                ("mass_g", "int"),
                ("notes", "text0"),
                ("mold_id", "opt_ref", "mold", "mold_code"),
                ("actor", "text"),
            ),
        ),
    ),
    (
        "mold_sand_consumption",
        recorded_handler(
            "mold_sand_consumption",
            "mold_sand_consumption",
            (
                ("mold_id", "ref", "mold", "mold_code"),
                ("batch_id", "ref", "sand_batch", "batch_code"),
                ("mass_g", "int"),
                ("cost_milli_cents", "int0"),
                ("test_code", "text0"),
                ("actor", "text"),
            ),
            audit_field="mold_code",
        ),
    ),
    (
        "spectrometer_readings",
        recorded_handler(
            "spectrometer_readings",
            "spectrometer_reading",
            (
                ("code", "text"),
                ("heat_id", "ref", "heat", "heat_code"),
                ("sample_kind", "member", specs.SAMPLE_KINDS, None),
                ("taken_at", "text"),
                ("actor", "text"),
                ("notes", "text0"),
            ),
            nested_specs=(
                (
                    "elements",
                    "reading_element",
                    "reading_id",
                    (("element", "element"), ("ppm", "int")),
                ),
            ),
        ),
    ),
    (
        "heat_decisions",
        recorded_handler(
            "heat_decisions",
            "heat_decision",
            (
                ("code", "text"),
                ("heat_id", "ref", "heat", "heat_code"),
                ("reading_id", "opt_ref", "spectrometer_reading", "reading_code"),
                ("decision", "member", specs.HEAT_DECISIONS, None),
                ("reason", "text0"),
                ("actor", "text"),
            ),
        ),
    ),
    (
        "correction_additions",
        recorded_handler(
            "correction_additions",
            "correction_addition",
            (
                ("code", "text"),
                ("heat_id", "ref", "heat", "heat_code"),
                ("element", "element"),
                ("grams", "int"),
                ("grade_bp", "int"),
                ("recovery_bp", "int"),
                ("predicted_ppm", "int"),
                ("actor", "text"),
            ),
        ),
    ),
)

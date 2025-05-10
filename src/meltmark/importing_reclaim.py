"""Bundle import for sand-reclamation sections: reclaimers,
batches with derived recovery/LOI verdicts, and energy use,
restored by business code."""

from meltmark import specs
from meltmark.bundle_rows import ACTOR_FIELD as _ACTOR
from meltmark.bundle_rows import CODE_FIELD as _CODE
from meltmark.bundle_rows import NOTES_FIELD as _NOTES
from meltmark.bundle_rows import Handler, recorded_section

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

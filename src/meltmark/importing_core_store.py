"""Bundle import for core-storage sections: stores, batches
with shelf-life status, and humidity readings, restored by
business code."""

from meltmark import specs
from meltmark.bundle_rows import ACTOR_FIELD as _ACTOR
from meltmark.bundle_rows import CODE_FIELD as _CODE
from meltmark.bundle_rows import NOTES_FIELD as _NOTES
from meltmark.bundle_rows import Handler, recorded_section

CORE_STORE_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "core_stores",
        "core_store",
        (
            _CODE,
            ("name", "text"),
            ("status", "member", specs.CORE_STORE_STATUSES, "open"),
            ("humidity_max_bp", "int"),
            ("shelf_life_days", "int"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "core_batches",
        "core_batch",
        (
            _CODE,
            ("store_id", "ref", "core_store", "store_code"),
            ("part_number", "text"),
            ("quantity", "int"),
            ("stored_on", "text"),
            ("status", "member", specs.CORE_BATCH_STATUSES, "stored"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "core_store_readings",
        "core_store_reading",
        (
            _CODE,
            ("store_id", "ref", "core_store", "store_code"),
            ("read_on", "text"),
            ("humidity_bp", "int"),
            ("temperature_c", "int0"),
            ("verdict", "member", specs.CORE_STORAGE_VERDICTS, None),
            _ACTOR,
        ),
    ),
)

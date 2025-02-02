"""Bundle import for operations sections: shift records and
downtime events behind the OEE numbers, and the layered process
audit schedules, questions and completions."""

from meltmark import specs
from meltmark.bundle_rows import ACTOR_FIELD as _ACTOR
from meltmark.bundle_rows import CODE_FIELD as _CODE
from meltmark.bundle_rows import Handler, recorded_section

OEE_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "shift_records",
        "shift_record",
        (
            _CODE,
            ("asset_code", "text"),
            ("shift_on", "text"),
            ("planned_minutes", "int"),
            ("ideal_cycle_seconds", "int"),
            ("total_count", "int0"),
            ("good_count", "int0"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "downtime_events",
        "downtime_event",
        (
            _CODE,
            ("asset_code", "text"),
            ("category", "member", specs.DOWNTIME_CATEGORIES, None),
            ("reason", "member", specs.DOWNTIME_REASONS, None),
            ("started_at", "text"),
            ("ended_at", "opt_text"),
            ("minutes", "int0"),
            ("note", "text0"),
            _ACTOR,
        ),
    ),
)


LPA_SCHEDULING_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "lpa_schedules",
        "lpa_schedule",
        (
            _CODE,
            ("layer", "member", specs.LPA_LAYERS, None),
            ("area", "member", specs.AUDIT_AREAS, None),
            ("frequency_days", "int"),
            ("auditor_role", "text0"),
            ("next_due_on", "text"),
            ("last_completed_on", "opt_text"),
            ("active", "int"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "lpa_questions",
        "lpa_question",
        (
            _CODE,
            ("layer", "member", specs.LPA_LAYERS, None),
            ("area", "text0"),
            ("question", "text"),
            ("active", "int"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "lpa_completions",
        "lpa_completion",
        (
            _CODE,
            ("schedule_id", "ref", "lpa_schedule", "schedule_code"),
            ("check_code", "text0"),
            ("completed_on", "text"),
            ("due_on", "text"),
            ("on_time", "int"),
            _ACTOR,
        ),
    ),
)

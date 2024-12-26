"""Special characteristics register: critical and significant
features, how each is controlled, and what happens when it drifts.

Every characteristic carries a control method from the control-plan
vocabulary and a reaction plan; a critical characteristic without
either is a finding waiting for an auditor. The report names parts
under order with no active critical characteristic declared, so the
gap is visible before PPAP asks.
"""

from typing import Any

from meltmark import specs, transitions
from meltmark.errors import ValidationError
from meltmark.store import Rows, Store, utc_now
from meltmark.units import clean_code, clean_part_number, clean_text


def create_characteristic(
    store: Store,
    actor: str | None,
    code: str,
    part_number: str,
    name: str,
    char_class: str,
    control_method: str,
    reaction_plan: str,
    specification: str = "",
    source: str = "",
) -> dict[str, Any]:
    code = clean_code(code, "characteristic code")
    char_class = specs.check_member(char_class, specs.CHARACTERISTIC_CLASSES, "class")
    control_method = specs.check_member(control_method, specs.CONTROL_METHODS, "control method")
    reaction_plan = specs.check_member(reaction_plan, specs.REACTION_PLANS, "reaction plan")
    if char_class == "critical" and control_method == "record_review":
        raise ValidationError(
            "a critical characteristic cannot be controlled by record review alone"
        )
    with store.audited(actor, "create", "special_characteristic", code) as entry:
        entry.detail = f"{part_number.strip()} {char_class} {name.strip()}"
        store.insert_unique(
            "INSERT INTO special_characteristics (code, part_number, name, class, "
            "control_method, reaction_plan, specification, source, status, actor, "
            "created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'active', ?, ?)",
            (
                code,
                clean_part_number(part_number),
                clean_text(name, "name"),
                char_class,
                control_method,
                reaction_plan,
                specification.strip(),
                source.strip(),
                entry.actor,
                utc_now(),
            ),
            "special characteristic",
            code,
        )
    return get_characteristic(store, code)


def get_characteristic(store: Store, code: str) -> dict[str, Any]:
    return store.by_code(
        "SELECT * FROM special_characteristics WHERE code = ?",
        code,
        "special characteristic",
        "characteristic code",
    )


def list_characteristics(
    store: Store,
    part_number: str | None = None,
    char_class: str | None = None,
    status: str | None = None,
) -> Rows:
    return store.filtered(
        "SELECT * FROM special_characteristics",
        [
            ("part_number = ?", part_number.strip() if part_number else None),
            specs.member_filter("class = ?", char_class, specs.CHARACTERISTIC_CLASSES, "class"),
            specs.member_filter("status = ?", status, specs.CHARACTERISTIC_STATUSES, "status"),
        ],
        "part_number, class, code",
    )


set_status = transitions.status_setter(
    "special_characteristic",
    "special_characteristics",
    "special characteristic",
    get_characteristic,
    specs.CHARACTERISTIC_STATUSES,
)


def characteristic_report(store: Store) -> dict[str, Any]:
    """Coverage by part and class; ordered parts with no active
    critical characteristic are named."""
    rows = store.rows(
        "SELECT part_number, class, COUNT(*) AS characteristics "
        "FROM special_characteristics WHERE status = 'active' "
        "GROUP BY part_number, class ORDER BY part_number, class"
    )
    methods = store.rows(
        "SELECT control_method, COUNT(*) AS characteristics "
        "FROM special_characteristics WHERE status = 'active' "
        "GROUP BY control_method ORDER BY characteristics DESC, control_method"
    )
    ordered_parts = store.rows(
        "SELECT DISTINCT part_number FROM orders "
        "WHERE status IN ('confirmed', 'in_production') ORDER BY part_number"
    )
    critical_parts = {
        str(row["part_number"])
        for row in store.rows(
            "SELECT DISTINCT part_number FROM special_characteristics "
            "WHERE status = 'active' AND class = 'critical'"
        )
    }
    return {
        "by_part_class": rows,
        "by_control_method": methods,
        "ordered_parts": [row["part_number"] for row in ordered_parts],
        "ordered_parts_without_critical": [
            row["part_number"]
            for row in ordered_parts
            if str(row["part_number"]) not in critical_parts
        ],
        "active_total": sum(int(row["characteristics"]) for row in rows),
    }

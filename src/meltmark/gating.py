"""Gating system design: sprue, runner and ingate areas with casting
and gating mass, judged by derived yield and area ratios.

Yield is casting mass over poured mass in basis points. Ratios are
stated against the sprue area in milli-units so a 1 : 1.2 : 1.4
system reads exactly. A design approves only after a passed trial
pour, and approving a revision retires the previously approved
revision of the same part in the same transaction."""

from typing import Any

from meltmark import specs
from meltmark.errors import ValidationError
from meltmark.store import Rows, Store, utc_now
from meltmark.units import clean_code, clean_text, require_positive


def create_design(
    store: Store,
    actor: str | None,
    code: str,
    part_number: str,
    system: str,
    sprue_area_mm2: int,
    runner_area_mm2: int,
    ingate_area_mm2: int,
    casting_g: int,
    gating_g: int,
    revision: str = "A",
    pour_time_s: int = 0,
    notes: str = "",
) -> dict[str, Any]:
    """Draft a gating design for one part revision."""
    cleaned = clean_code(code, "design code")
    part = clean_text(part_number, "part number")
    chosen = specs.check_member(system, specs.GATING_SYSTEMS, "gating system")
    for value, label in (
        (sprue_area_mm2, "sprue area"),
        (runner_area_mm2, "runner area"),
        (ingate_area_mm2, "ingate area"),
        (casting_g, "casting mass"),
        (gating_g, "gating mass"),
    ):
        require_positive(value, label)
    if pour_time_s < 0:
        raise ValidationError(f"pour time must not be negative, got {pour_time_s}")
    with store.audited(actor, "create", "gating_design", cleaned) as entry:
        entry.detail = f"part={part} rev={revision.strip().upper()} system={chosen}"
        store.insert_unique(
            "INSERT INTO gating_designs (code, part_number, revision, system, "
            "sprue_area_mm2, runner_area_mm2, ingate_area_mm2, casting_g, gating_g, "
            "pour_time_s, notes, actor, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                cleaned,
                part,
                revision.strip().upper() or "A",
                chosen,
                sprue_area_mm2,
                runner_area_mm2,
                ingate_area_mm2,
                casting_g,
                gating_g,
                pour_time_s,
                notes.strip(),
                entry.actor,
                utc_now(),
            ),
            "gating design",
            cleaned,
        )
    return get_design(store, cleaned)


def _decorate(store: Store, rows: Rows) -> Rows:
    store.attach_children(rows, "gating_trials", "design_id", "trials", "poured_on, code")
    for row in rows:
        poured = int(row["casting_g"]) + int(row["gating_g"])
        row["yield_bp"] = int(row["casting_g"]) * 10_000 // poured
        sprue = int(row["sprue_area_mm2"])
        row["runner_ratio_milli"] = int(row["runner_area_mm2"]) * 1000 // sprue
        row["ingate_ratio_milli"] = int(row["ingate_area_mm2"]) * 1000 // sprue
        row["trial_count"] = len(row["trials"])
        row["passed_trials"] = sum(1 for t in row["trials"] if t["verdict"] == "pass")
    return rows


def get_design(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(
        "SELECT * FROM gating_designs WHERE code = ?", code, "gating design", "design code"
    )
    return _decorate(store, [row])[0]


def list_designs(store: Store, part_number: str | None = None, status: str | None = None) -> Rows:
    rows = store.filtered(
        "SELECT * FROM gating_designs",
        [
            ("part_number = ?", part_number.strip() if part_number else None),
            specs.member_filter("status = ?", status, specs.GATING_DESIGN_STATUSES, "status"),
        ],
        "part_number, revision",
    )
    return _decorate(store, rows)


def approved_design(store: Store, part_number: str) -> dict[str, Any] | None:
    """The approved gating design in force for a part, if any."""
    row = store.one(
        "SELECT * FROM gating_designs WHERE part_number = ? AND status = 'approved'",
        (part_number.strip(),),
    )
    return _decorate(store, [row])[0] if row else None

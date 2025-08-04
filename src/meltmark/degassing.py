"""Degassing: rotary impellers, porous plugs and lances strip
dissolved hydrogen from aluminium melts before pouring.

A treatment is judged by measured hydrogen after against the
unit's limit: at or under the limit the melt is ready, within
a fifth above it is watch, beyond that not ready. Minutes run
and rotor speed are recorded for diagnosis, but neither turns
a gassy melt into a ready one."""

from typing import Any

from meltmark import specs, transitions
from meltmark.errors import ValidationError
from meltmark.store import Rows, Store
from meltmark.units import clean_code, clean_text, require_positive


def hydrogen_verdict(limit_milli: int, after_milli: int) -> str:
    """Ready at the limit, watch to 120% of it, else not ready."""
    if after_milli <= limit_milli:
        return "ready"
    if after_milli * 100 <= limit_milli * 120:
        return "watch"
    return "not_ready"


def create_degasser(
    store: Store,
    actor: str | None,
    code: str,
    name: str,
    kind: str,
    hydrogen_limit_milli: int,
    rotor_rpm: int = 0,
    notes: str = "",
) -> dict[str, Any]:
    """Register one degassing unit with its hydrogen limit."""
    cleaned = clean_code(code, "degasser code")
    chosen = specs.check_member(kind, specs.DEGASSER_KINDS, "degasser kind")
    require_positive(hydrogen_limit_milli, "hydrogen limit")
    if rotor_rpm < 0:
        raise ValidationError("rotor rpm must not be negative")
    store.insert_audited(
        actor,
        "degasser",
        cleaned,
        f"kind={chosen} hydrogen_limit_milli={hydrogen_limit_milli}",
        "degassers",
        {
            "code": cleaned,
            "name": clean_text(name, "degasser name"),
            "kind": chosen,
            "rotor_rpm": rotor_rpm,
            "hydrogen_limit_milli": hydrogen_limit_milli,
            "status": "available",
            "notes": notes.strip(),
        },
        "degasser",
    )
    return get_degasser(store, cleaned)


def _decorate(store: Store, rows: Rows) -> Rows:
    store.attach_children(rows, "degas_treatments", "degasser_id", "treatments", "treated_on, code")
    for row in rows:
        treatments = row["treatments"]
        row["treatment_count"] = len(treatments)
        row["ready_count"] = sum(1 for t in treatments if t["verdict"] == "ready")
        row["not_ready_count"] = sum(1 for t in treatments if t["verdict"] == "not_ready")
        row["mean_removed_milli"] = (
            sum(
                int(t["hydrogen_before_milli"]) - int(t["hydrogen_after_milli"]) for t in treatments
            )
            // len(treatments)
            if treatments
            else None
        )
        row["latest_verdict"] = treatments[-1]["verdict"] if treatments else None
    return rows


def get_degasser(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code("SELECT * FROM degassers WHERE code = ?", code, "degasser", "degasser code")
    return _decorate(store, [row])[0]


def list_degassers(
    store: Store,
    kind: str | None = None,
    status: str | None = None,
) -> Rows:
    rows = store.filtered(
        "SELECT * FROM degassers",
        [
            specs.member_filter("kind = ?", kind, specs.DEGASSER_KINDS, "kind"),
            specs.member_filter("status = ?", status, specs.DEGASSER_STATUSES, "status"),
        ],
        "kind, code",
    )
    return _decorate(store, rows)


# Available, in use, maintenance, retired; retired is terminal.
set_degasser_status = transitions.status_setter(
    "degasser", "degassers", "degasser", get_degasser,
    specs.DEGASSER_STATUSES, final=("retired",),
    final_suffix="; status is final", action="degasser_status",
    allow_noop=True, detail_arrow=True,
)  # fmt: skip

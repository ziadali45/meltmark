"""Degassing: rotary impellers, porous plugs and lances strip
dissolved hydrogen from aluminium melts before pouring.

A treatment is judged by measured hydrogen after against the
unit's limit: at or under the limit the melt is ready, within
a fifth above it is watch, beyond that not ready. Minutes run
and rotor speed are recorded for diagnosis, but neither turns
a gassy melt into a ready one."""

from typing import Any

from meltmark import specs, transitions
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Rows, Store
from meltmark.units import clean_code, clean_text, date_or_today, require_positive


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


def record_treatment(
    store: Store,
    actor: str | None,
    code: str,
    degasser_code: str,
    minutes: int,
    hydrogen_before_milli: int,
    hydrogen_after_milli: int,
    heat_code: str = "",
    alloy_code: str = "",
    treated_on: str | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """Record one treatment; verdict from hydrogen after vs limit."""
    cleaned = clean_code(code, "treatment code")
    unit = get_degasser(store, degasser_code)
    if unit["status"] in ("maintenance", "retired"):
        raise ConflictError(f"degasser {unit['code']} is {unit['status']}; treatments closed")
    require_positive(minutes, "minutes")
    require_positive(hydrogen_before_milli, "hydrogen before")
    if hydrogen_after_milli < 0:
        raise ValidationError("hydrogen after must not be negative")
    verdict = hydrogen_verdict(int(unit["hydrogen_limit_milli"]), hydrogen_after_milli)
    store.insert_audited(
        actor,
        "degas_treatment",
        cleaned,
        f"degasser={unit['code']} verdict={verdict}",
        "degas_treatments",
        {
            "code": cleaned,
            "degasser_id": unit["id"],
            "heat_code": heat_code.strip(),
            "alloy_code": alloy_code.strip(),
            "minutes": minutes,
            "hydrogen_before_milli": hydrogen_before_milli,
            "hydrogen_after_milli": hydrogen_after_milli,
            "verdict": verdict,
            "treated_on": date_or_today(treated_on, "treated on"),
            "notes": notes.strip(),
        },
        "degas treatment",
    )
    return get_degasser(store, str(unit["code"]))


def degassing_report(store: Store) -> dict[str, Any]:
    """Readiness by unit and alloy: melts left not ready are the
    exit-1 fact, mean removal shows whether units still work."""
    units = [u for u in list_degassers(store) if u["status"] != "retired"]
    not_ready = [
        {
            "code": t["code"],
            "degasser": u["code"],
            "heat_code": t["heat_code"],
            "hydrogen_after_milli": t["hydrogen_after_milli"],
        }
        for u in units
        for t in u["treatments"]
        if t["verdict"] == "not_ready"
    ]
    by_alloy: dict[str, dict[str, int]] = {}
    for unit in units:
        for treatment in unit["treatments"]:
            alloy = str(treatment["alloy_code"]) or "(unspecified)"
            entry = by_alloy.setdefault(alloy, {"treatments": 0, "ready": 0})
            entry["treatments"] += 1
            entry["ready"] += 1 if treatment["verdict"] == "ready" else 0
    return {
        "units": len(units),
        "treatments": sum(int(u["treatment_count"]) for u in units),
        "not_ready": not_ready,
        "by_alloy": [{"alloy_code": a, **totals} for a, totals in sorted(by_alloy.items())],
    }

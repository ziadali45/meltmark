"""Core shooters: cold-box and hot-box machines that blow sand
cores, the shots they fire, and the amine scrubber readings
that prove the exhaust is under control.

A shot records the core box, sand and amine used, cure time
and good against scrap cores, so yield and amine per good
core are derived from production rows. Scrubber readings are
judged against the limit recorded on the machine: pass at or
below the limit, watch to 120 percent, fail above it."""

from typing import Any

from meltmark import specs, transitions
from meltmark.errors import ValidationError
from meltmark.store import Rows, Store
from meltmark.units import clean_code, clean_text


def create_shooter(
    store: Store,
    actor: str | None,
    code: str,
    name: str,
    kind: str = "cold_box",
    amine_limit_milli_ppm: int = 0,
    notes: str = "",
) -> dict[str, Any]:
    """Register one core shooter with its scrubber amine limit."""
    cleaned = clean_code(code, "shooter code")
    if kind not in specs.SHOOTER_KINDS:
        raise ValidationError(f"kind must be one of {', '.join(specs.SHOOTER_KINDS)}")
    if amine_limit_milli_ppm < 0:
        raise ValidationError("amine limit must not be negative")
    store.insert_audited(
        actor,
        "core_shooter",
        cleaned,
        f"name={name.strip()} kind={kind}",
        "core_shooters",
        {
            "code": cleaned,
            "name": clean_text(name, "shooter name"),
            "kind": kind,
            "amine_limit_milli_ppm": amine_limit_milli_ppm,
            "status": "available",
            "notes": notes.strip(),
        },
        "core shooter",
    )
    return get_shooter(store, cleaned)


def _decorate(store: Store, rows: Rows) -> Rows:
    store.attach_children(rows, "shooter_shots", "shooter_id", "shots", "shot_on, code")
    store.attach_children(rows, "scrubber_readings", "shooter_id", "readings", "read_on, code")
    for row in rows:
        shots = row["shots"]
        good = sum(int(s["good_cores"]) for s in shots)
        scrap = sum(int(s["scrap_cores"]) for s in shots)
        amine = sum(int(s["amine_ml"]) for s in shots)
        row["shots_count"] = len(shots)
        row["good_cores"] = good
        row["scrap_cores"] = scrap
        row["yield_bp"] = good * 10000 // (good + scrap) if good + scrap else None
        row["amine_ml"] = amine
        row["amine_ml_per_good_core"] = amine // good if good else None
        row["sand_kg"] = sum(int(s["sand_kg"]) for s in shots)
        readings = row["readings"]
        row["latest_verdict"] = readings[-1]["verdict"] if readings else None
        row["latest_amine_milli_ppm"] = readings[-1]["amine_milli_ppm"] if readings else None
    return rows


def get_shooter(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(
        "SELECT * FROM core_shooters WHERE code = ?", code, "core shooter", "shooter code"
    )
    return _decorate(store, [row])[0]


def list_shooters(store: Store, kind: str | None = None, status: str | None = None) -> Rows:
    rows = store.filtered(
        "SELECT * FROM core_shooters",
        [
            specs.member_filter("kind = ?", kind, specs.SHOOTER_KINDS, "kind"),
            specs.member_filter("status = ?", status, specs.SHOOTER_STATUSES, "status"),
        ],
        "name, code",
    )
    return _decorate(store, rows)


# Available, in use, maintenance, retired; retired is terminal.
set_shooter_status = transitions.status_setter(
    "core_shooter", "core_shooters", "core shooter", get_shooter,
    specs.SHOOTER_STATUSES, final=("retired",),
    final_suffix="; status is final", action="core_shooter_status",
    allow_noop=True, detail_arrow=True,
)  # fmt: skip

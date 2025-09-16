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
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Rows, Store
from meltmark.units import clean_code, clean_text, date_or_today, require_positive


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


def record_shot(
    store: Store,
    actor: str | None,
    code: str,
    shooter_code: str,
    core_box: str,
    sand_kg: int,
    good_cores: int,
    part_number: str = "",
    amine_ml: int = 0,
    cure_seconds: int = 0,
    scrap_cores: int = 0,
    shot_on: str | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """Record one production shot: sand, amine, good and scrap."""
    cleaned = clean_code(code, "shot code")
    require_positive(sand_kg, "sand kg")
    if good_cores < 0 or scrap_cores < 0 or amine_ml < 0 or cure_seconds < 0:
        raise ValidationError("core counts, amine and cure time must not be negative")
    if good_cores + scrap_cores == 0:
        raise ValidationError("a shot must make at least one core, good or scrap")
    shooter = get_shooter(store, shooter_code)
    if shooter["status"] in ("maintenance", "retired"):
        raise ConflictError(f"shooter {shooter['code']} is {shooter['status']}; cannot shoot")
    store.insert_audited(
        actor,
        "shooter_shot",
        cleaned,
        f"shooter={shooter['code']} box={core_box.strip()} good={good_cores}",
        "shooter_shots",
        {
            "code": cleaned,
            "shooter_id": shooter["id"],
            "core_box": clean_text(core_box, "core box"),
            "part_number": part_number.strip(),
            "sand_kg": sand_kg,
            "amine_ml": amine_ml,
            "cure_seconds": cure_seconds,
            "good_cores": good_cores,
            "scrap_cores": scrap_cores,
            "shot_on": date_or_today(shot_on, "shot date"),
            "notes": notes.strip(),
        },
        "shooter shot",
    )
    return get_shooter(store, str(shooter["code"]))


def scrubber_verdict(limit_milli_ppm: int, amine_milli_ppm: int) -> str:
    """Pass at the limit, watch to 120 percent, fail above."""
    if limit_milli_ppm <= 0:
        return "watch"
    if amine_milli_ppm <= limit_milli_ppm:
        return "pass"
    if amine_milli_ppm * 100 <= limit_milli_ppm * 120:
        return "watch"
    return "fail"


def record_reading(
    store: Store,
    actor: str | None,
    code: str,
    shooter_code: str,
    amine_milli_ppm: int,
    read_on: str | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """Record one scrubber outlet reading against the limit."""
    cleaned = clean_code(code, "reading code")
    if amine_milli_ppm < 0:
        raise ValidationError("amine reading must not be negative")
    shooter = get_shooter(store, shooter_code)
    verdict = scrubber_verdict(int(shooter["amine_limit_milli_ppm"]), amine_milli_ppm)
    store.insert_audited(
        actor,
        "scrubber_reading",
        cleaned,
        f"shooter={shooter['code']} amine={amine_milli_ppm} verdict={verdict}",
        "scrubber_readings",
        {
            "code": cleaned,
            "shooter_id": shooter["id"],
            "read_on": date_or_today(read_on, "read date"),
            "amine_milli_ppm": amine_milli_ppm,
            "verdict": verdict,
            "notes": notes.strip(),
        },
        "scrubber reading",
    )
    return get_shooter(store, str(shooter["code"]))


def report(store: Store) -> dict[str, Any]:
    """Yield, amine use and scrubber health by machine."""
    rows = list_shooters(store)
    return {
        "shooters": len(rows),
        "good_cores": sum(int(r["good_cores"]) for r in rows),
        "scrap_cores": sum(int(r["scrap_cores"]) for r in rows),
        "amine_ml": sum(int(r["amine_ml"]) for r in rows),
        "failing_scrubbers": [
            {"code": r["code"], "latest_amine_milli_ppm": r["latest_amine_milli_ppm"]}
            for r in rows
            if r["latest_verdict"] == "fail"
        ],
        "never_measured": [r["code"] for r in rows if r["latest_verdict"] is None],
        "low_yield": [
            {"code": r["code"], "yield_bp": r["yield_bp"]}
            for r in rows
            if r["yield_bp"] is not None and int(r["yield_bp"]) < 9000
        ],
        "by_shooter": [
            {
                "code": r["code"],
                "kind": r["kind"],
                "good_cores": r["good_cores"],
                "yield_bp": r["yield_bp"],
                "amine_ml_per_good_core": r["amine_ml_per_good_core"],
                "latest_verdict": r["latest_verdict"],
            }
            for r in rows
        ],
    }

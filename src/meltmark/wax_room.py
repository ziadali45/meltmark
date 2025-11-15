"""Wax room: investment-casting wax patterns injected at a
controlled temperature from virgin and reclaimed wax.

Injectors carry their temperature window; batches carry kind,
mass and ash content. An injection outside the window or from
a quarantined batch is refused, and pattern yield plus wax
per good pattern come from the injection rows themselves."""

from typing import Any

from meltmark import specs, transitions
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Rows, Store
from meltmark.units import clean_code, clean_text, date_or_today


def create_injector(
    store: Store,
    actor: str | None,
    code: str,
    name: str,
    temp_min_c: int = 0,
    temp_max_c: int = 0,
    notes: str = "",
) -> dict[str, Any]:
    """Register one wax injector with its temperature window."""
    cleaned = clean_code(code, "injector code")
    if temp_min_c < 0 or temp_max_c < temp_min_c:
        raise ValidationError("temperature window must be a valid range")
    store.insert_audited(
        actor,
        "wax_injector",
        cleaned,
        f"name={name.strip()} window={temp_min_c}-{temp_max_c}C",
        "wax_injectors",
        {
            "code": cleaned,
            "name": clean_text(name, "injector name"),
            "temp_min_c": temp_min_c,
            "temp_max_c": temp_max_c,
            "status": "available",
            "notes": notes.strip(),
        },
        "wax injector",
    )
    return get_injector(store, cleaned)


def _decorate_injectors(store: Store, rows: Rows) -> Rows:
    store.attach_children(rows, "wax_injections", "injector_id", "injections", "injected_on, code")
    for row in rows:
        injections = row["injections"]
        good = sum(int(i["good_patterns"]) for i in injections)
        scrap = sum(int(i["scrap_patterns"]) for i in injections)
        wax = sum(int(i["wax_kg"]) for i in injections)
        row["injections_count"] = len(injections)
        row["good_patterns"] = good
        row["scrap_patterns"] = scrap
        row["yield_bp"] = good * 10000 // (good + scrap) if good + scrap else None
        row["wax_kg"] = wax
        row["grams_per_good_pattern"] = wax * 1000 // good if good else None
    return rows


def get_injector(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(
        "SELECT * FROM wax_injectors WHERE code = ?", code, "wax injector", "injector code"
    )
    return _decorate_injectors(store, [row])[0]


def list_injectors(store: Store, status: str | None = None) -> Rows:
    rows = store.filtered(
        "SELECT * FROM wax_injectors",
        [specs.member_filter("status = ?", status, specs.INJECTOR_STATUSES, "status")],
        "name, code",
    )
    return _decorate_injectors(store, rows)


# Available, in use, maintenance, retired; retired is terminal.
set_injector_status = transitions.status_setter(
    "wax_injector", "wax_injectors", "wax injector", get_injector,
    specs.INJECTOR_STATUSES, final=("retired",),
    final_suffix="; status is final", action="wax_injector_status",
    allow_noop=True, detail_arrow=True,
)  # fmt: skip


def create_batch(
    store: Store,
    actor: str | None,
    code: str,
    kg: int,
    kind: str = "virgin",
    ash_bp: int = 0,
    received_on: str | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """Receive one wax batch with its ash content."""
    cleaned = clean_code(code, "batch code")
    if kind not in specs.WAX_KINDS:
        raise ValidationError(f"kind must be one of {', '.join(specs.WAX_KINDS)}")
    if kg <= 0 or ash_bp < 0:
        raise ValidationError("batch mass must be positive and ash not negative")
    store.insert_audited(
        actor,
        "wax_batch",
        cleaned,
        f"kind={kind} kg={kg} ash_bp={ash_bp}",
        "wax_batches",
        {
            "code": cleaned,
            "kind": kind,
            "kg": kg,
            "ash_bp": ash_bp,
            "received_on": date_or_today(received_on, "received date"),
            "status": "available",
            "notes": notes.strip(),
        },
        "wax batch",
    )
    return get_batch(store, cleaned)


def get_batch(store: Store, code: str) -> dict[str, Any]:
    return store.by_code(
        "SELECT * FROM wax_batches WHERE code = ?", code, "wax batch", "batch code"
    )


def list_batches(store: Store, kind: str | None = None, status: str | None = None) -> Rows:
    return store.filtered(
        "SELECT * FROM wax_batches",
        [
            specs.member_filter("kind = ?", kind, specs.WAX_KINDS, "kind"),
            specs.member_filter("status = ?", status, specs.WAX_BATCH_STATUSES, "status"),
        ],
        "received_on, code",
    )


# Available, in use, quarantined, exhausted; exhausted is final.
set_batch_status = transitions.status_setter(
    "wax_batch", "wax_batches", "wax batch", get_batch,
    specs.WAX_BATCH_STATUSES, final=("exhausted",),
    final_suffix="; status is final", action="wax_batch_status",
    allow_noop=True, detail_arrow=True,
)  # fmt: skip


def record_injection(
    store: Store,
    actor: str | None,
    code: str,
    injector_code: str,
    batch_code: str,
    temp_c: int,
    good_patterns: int,
    part_number: str = "",
    scrap_patterns: int = 0,
    wax_kg: int = 0,
    injected_on: str | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """Record one injection run inside the temperature window."""
    cleaned = clean_code(code, "injection code")
    if good_patterns < 0 or scrap_patterns < 0 or wax_kg < 0:
        raise ValidationError("pattern counts and wax mass must not be negative")
    if good_patterns + scrap_patterns == 0:
        raise ValidationError("an injection must make at least one pattern")
    injector = get_injector(store, injector_code)
    if injector["status"] in ("maintenance", "retired"):
        raise ConflictError(f"injector {injector['code']} is {injector['status']}")
    if not int(injector["temp_min_c"]) <= temp_c <= int(injector["temp_max_c"]):
        raise ConflictError(
            f"temperature {temp_c}C is outside the "
            f"{injector['temp_min_c']}-{injector['temp_max_c']}C window"
        )
    batch = get_batch(store, batch_code)
    if batch["status"] in ("quarantined", "exhausted"):
        raise ConflictError(f"wax batch {batch['code']} is {batch['status']}")
    store.insert_audited(
        actor,
        "wax_injection",
        cleaned,
        f"injector={injector['code']} batch={batch['code']} good={good_patterns}",
        "wax_injections",
        {
            "code": cleaned,
            "injector_id": injector["id"],
            "batch_id": batch["id"],
            "part_number": part_number.strip(),
            "temp_c": temp_c,
            "good_patterns": good_patterns,
            "scrap_patterns": scrap_patterns,
            "wax_kg": wax_kg,
            "injected_on": date_or_today(injected_on, "injected date"),
            "notes": notes.strip(),
        },
        "wax injection",
    )
    return get_injector(store, str(injector["code"]))


def report(store: Store, ash_limit_bp: int = 50) -> dict[str, Any]:
    """Pattern yield, wax use and high-ash batches."""
    injectors = list_injectors(store)
    batches = list_batches(store)
    return {
        "injectors": len(injectors),
        "good_patterns": sum(int(i["good_patterns"]) for i in injectors),
        "scrap_patterns": sum(int(i["scrap_patterns"]) for i in injectors),
        "wax_kg": sum(int(i["wax_kg"]) for i in injectors),
        "batches": len(batches),
        "wax_stock_kg": sum(
            int(b["kg"]) for b in batches if b["status"] in ("available", "in_use")
        ),
        "high_ash_batches": [
            {"code": b["code"], "kind": b["kind"], "ash_bp": b["ash_bp"]}
            for b in batches
            if int(b["ash_bp"]) > ash_limit_bp and b["status"] != "exhausted"
        ],
        "quarantined": [b["code"] for b in batches if b["status"] == "quarantined"],
        "low_yield": [
            {"code": i["code"], "yield_bp": i["yield_bp"]}
            for i in injectors
            if i["yield_bp"] is not None and int(i["yield_bp"]) < 9000
        ],
        "by_injector": [
            {
                "code": i["code"],
                "good_patterns": i["good_patterns"],
                "yield_bp": i["yield_bp"],
                "grams_per_good_pattern": i["grams_per_good_pattern"],
            }
            for i in injectors
        ],
    }

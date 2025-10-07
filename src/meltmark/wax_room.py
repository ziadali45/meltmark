"""Wax room: investment-casting wax patterns injected at a
controlled temperature from virgin and reclaimed wax.

Injectors carry their temperature window; batches carry kind,
mass and ash content. An injection outside the window or from
a quarantined batch is refused, and pattern yield plus wax
per good pattern come from the injection rows themselves."""

from typing import Any

from meltmark import specs, transitions
from meltmark.errors import ValidationError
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

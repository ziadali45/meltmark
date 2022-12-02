"""Molding sand: batches with declared test ranges, lab tests, stock
events, and consumption into molds.

Units are exact integers: moisture and clay in basis points, permeability
as the AFS number, green strength in deci-kPa. The documented rule for
mold preparation is strict: a batch may only be consumed into a mold when
its latest test is in spec; an untested or out-of-spec batch blocks, and
a passing test within a tenth of any range edge warns instead."""

import sqlite3
from typing import Any

from meltmark import molds, specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store, utc_now
from meltmark.units import (
    clean_code,
    clean_text,
    code_filter,
    like_pattern,
    parse_moment,
    require_non_negative,
    require_positive,
)

# The four judged properties: (measured key, label, unit, min column, max
# column) so judging reads the batch's declared ranges by name.
PROPERTIES = (
    ("moisture_bp", "moisture", "bp", "moisture_min_bp", "moisture_max_bp"),
    ("permeability", "permeability", "AFS", "permeability_min", "permeability_max"),
    (
        "green_strength_dkpa",
        "green strength",
        "deci-kPa",
        "green_strength_min_dkpa",
        "green_strength_max_dkpa",
    ),
    ("clay_bp", "clay content", "bp", "clay_min_bp", "clay_max_bp"),
)


def _check_range(label: str, low: int, high: int, ceiling: int) -> None:
    if not (0 <= low <= high <= ceiling):
        raise ValidationError(f"{label} range must satisfy 0 <= min <= max <= {ceiling}")


def create_batch(
    store: Store,
    actor: str | None,
    code: str,
    name: str,
    kind: str,
    moisture_bp: tuple[int, int],
    permeability: tuple[int, int],
    green_strength_dkpa: tuple[int, int],
    clay_bp: tuple[int, int],
    cost_cents_per_kg: int = 0,
) -> dict[str, Any]:
    """Register a sand batch with the ranges its tests are judged against.
    Stock starts at zero; preparation events add mass."""
    code = clean_code(code, "sand batch code")
    name = clean_text(name, "sand batch name")
    kind = specs.check_member(kind, specs.SAND_KINDS, "sand kind")
    _check_range("moisture", *moisture_bp, 10_000)
    _check_range("permeability", *permeability, 1_000)
    _check_range("green strength", *green_strength_dkpa, 10_000)
    _check_range("clay content", *clay_bp, 10_000)
    require_non_negative(cost_cents_per_kg, "sand cost per kg")
    with store.audited(actor, "create", "sand_batch", code) as entry:
        entry.detail = f"kind={kind}"
        store.insert_unique(
            "INSERT INTO sand_batches (code, name, kind, cost_cents_per_kg, "
            "moisture_min_bp, moisture_max_bp, permeability_min, permeability_max, "
            "green_strength_min_dkpa, green_strength_max_dkpa, clay_min_bp, "
            "clay_max_bp, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                code,
                name,
                kind,
                cost_cents_per_kg,
                moisture_bp[0],
                moisture_bp[1],
                permeability[0],
                permeability[1],
                green_strength_dkpa[0],
                green_strength_dkpa[1],
                clay_bp[0],
                clay_bp[1],
                utc_now(),
            ),
            "sand batch",
            code,
        )
    return get_batch(store, code)


def _latest_test(store: Store, batch_id: int) -> dict[str, Any] | None:
    return store.one(
        "SELECT * FROM sand_tests WHERE batch_id = ? ORDER BY tested_at DESC, id DESC LIMIT 1",
        (batch_id,),
    )


def get_batch(store: Store, code: str) -> dict[str, Any]:
    code = clean_code(code, "sand batch code")
    row = store.one_or_raise(
        "SELECT * FROM sand_batches WHERE code = ?", (code,), "sand batch", code
    )
    row["latest_test"] = _latest_test(store, int(row["id"]))
    row["usable"] = (
        row["status"] == "active"
        and row["latest_test"] is not None
        and row["latest_test"]["verdict"] == "in_spec"
    )
    return row


def list_batches(
    store: Store,
    kind: str | None = None,
    status: str | None = None,
    search: str | None = None,
) -> list[dict[str, Any]]:
    rows = store.filtered(
        "SELECT b.*, (SELECT verdict FROM sand_tests t WHERE t.batch_id = b.id "
        "ORDER BY t.tested_at DESC, t.id DESC LIMIT 1) AS latest_verdict "
        "FROM sand_batches b",
        [
            specs.member_filter("b.kind = ?", kind, specs.SAND_KINDS, "sand kind"),
            specs.member_filter("b.status = ?", status, specs.SAND_BATCH_STATUSES, "status"),
            ("b.name LIKE ? ESCAPE '\\'", like_pattern(search) if search else None),
        ],
        "b.code",
    )
    return rows


def set_batch_status(store: Store, actor: str | None, code: str, status: str) -> dict[str, Any]:
    status = specs.check_member(status, specs.SAND_BATCH_STATUSES, "status")
    with store.audited(actor, "set_status", "sand_batch", code) as entry:
        batch = get_batch(store, code)
        if batch["status"] == status:
            raise ConflictError(f"sand batch {batch['code']} is already {status}")
        store.conn.execute("UPDATE sand_batches SET status = ? WHERE id = ?", (status, batch["id"]))
        entry.code, entry.detail = batch["code"], f"status={status}"
    return get_batch(store, code)


def judge_test(batch: dict[str, Any], measured: dict[str, int]) -> dict[str, Any]:
    """Judge measurements against a batch's declared ranges. A property
    within a tenth of the range width from an edge warns (near_edge)
    instead of failing; only below_min/above_max make the test fail."""
    results: list[dict[str, Any]] = []
    for key, label, unit, min_col, max_col in PROPERTIES:
        low, high, value = int(batch[min_col]), int(batch[max_col]), measured[key]
        if value < low:
            verdict = "below_min"
        elif value > high:
            verdict = "above_max"
        elif min(value - low, high - value) * 10 <= high - low:
            verdict = "near_edge"
        else:
            verdict = "in_range"
        results.append(
            {
                "property": label,
                "unit": unit,
                "measured": value,
                "min": low,
                "max": high,
                "verdict": verdict,
            }
        )
    failed = [r["property"] for r in results if r["verdict"] in ("below_min", "above_max")]
    return {
        "verdict": "out_of_spec" if failed else "in_spec",
        "failed": failed,
        "warnings": [r["property"] for r in results if r["verdict"] == "near_edge"],
        "results": results,
    }


def record_test(
    store: Store,
    actor: str | None,
    code: str,
    batch_code: str,
    moisture_bp: int,
    permeability: int,
    green_strength_dkpa: int,
    clay_bp: int,
    tested_at: str | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """Record one sand lab test; the computed verdict is stored with it so
    the judgement at the time stays on record."""
    code = clean_code(code, "sand test code")
    measured = {
        "moisture_bp": moisture_bp,
        "permeability": permeability,
        "green_strength_dkpa": green_strength_dkpa,
        "clay_bp": clay_bp,
    }
    for key, _label, _unit, _lo, _hi in PROPERTIES:
        require_non_negative(measured[key], key)
    if moisture_bp > 10_000 or clay_bp > 10_000:
        raise ValidationError("moisture and clay cannot exceed 100% (10000 bp)")
    stamp = parse_moment(tested_at, "tested at").isoformat() if tested_at else utc_now()
    with store.audited(actor, "record_test", "sand_batch", batch_code) as entry:
        batch = get_batch(store, batch_code)
        judged = judge_test(batch, measured)
        entry.code = batch["code"]
        entry.detail = f"{code} {judged['verdict']}"
        store.insert_unique(
            "INSERT INTO sand_tests (code, batch_id, moisture_bp, permeability, "
            "green_strength_dkpa, clay_bp, verdict, tested_at, actor, notes, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                code,
                batch["id"],
                moisture_bp,
                permeability,
                green_strength_dkpa,
                clay_bp,
                judged["verdict"],
                stamp,
                entry.actor,
                notes.strip(),
                utc_now(),
            ),
            "sand test",
            code,
        )
    return get_test(store, code) | {"judgement": judged}


def get_test(store: Store, code: str) -> dict[str, Any]:
    code = clean_code(code, "sand test code")
    return store.one_or_raise(
        "SELECT t.*, b.code AS batch_code FROM sand_tests t "
        "JOIN sand_batches b ON b.id = t.batch_id WHERE t.code = ?",
        (code,),
        "sand test",
        code,
    )


def list_tests(
    store: Store, batch_code: str | None = None, verdict: str | None = None
) -> list[dict[str, Any]]:
    """Sand tests oldest first, optionally one batch or one verdict."""
    return store.filtered(
        "SELECT t.*, b.code AS batch_code FROM sand_tests t "
        "JOIN sand_batches b ON b.id = t.batch_id",
        [
            code_filter("b.code = ?", batch_code, "sand batch code"),
            specs.member_filter("t.verdict = ?", verdict, specs.SAND_VERDICTS, "verdict"),
        ],
        "t.tested_at, t.code",
    )


def record_event(
    store: Store,
    actor: str | None,
    code: str,
    batch_code: str,
    kind: str,
    mass_g: int,
    notes: str = "",
) -> dict[str, Any]:
    """Move sand stock: prepare and reclaim add mass, discard removes it,
    adjust sets a counted correction (signed). Stock may never go
    negative; the event and the new stock land in one transaction."""
    code = clean_code(code, "sand event code")
    kind = specs.check_member(kind, specs.SAND_EVENT_KINDS, "sand event kind")
    if kind == "adjust":
        if mass_g == 0:
            raise ValidationError("a sand adjustment must not be zero")
    else:
        require_positive(mass_g, "sand event mass")
    delta = -mass_g if kind == "discard" else mass_g
    with store.audited(actor, f"sand_{kind}", "sand_batch", batch_code) as entry:
        batch = get_batch(store, batch_code)
        if batch["status"] == "retired" and kind in ("prepare", "reclaim"):
            raise ConflictError(f"sand batch {batch['code']} is retired; no new stock")
        new_stock = int(batch["stock_g"]) + delta
        if new_stock < 0:
            raise ConflictError(
                f"sand batch {batch['code']} holds {batch['stock_g']} g; cannot remove {-delta} g"
            )
        entry.code, entry.detail = batch["code"], f"{code} {delta:+d}g stock={new_stock}g"
        store.insert_unique(
            "INSERT INTO sand_events (code, batch_id, kind, mass_g, actor, notes, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (code, batch["id"], kind, mass_g, entry.actor, notes.strip(), utc_now()),
            "sand event",
            code,
        )
        store.conn.execute(
            "UPDATE sand_batches SET stock_g = ? WHERE id = ?", (new_stock, batch["id"])
        )
    return get_batch(store, batch_code) | {"event_code": code, "delta_g": delta}


def consume_for_mold(
    store: Store, actor: str | None, mold_code: str, batch_code: str, mass_g: int
) -> dict[str, Any]:
    """Consume sand into a prepared mold. The documented rule blocks when
    the batch is not active, has no test, or its latest test is out of
    spec; a passing test near a range edge returns warnings instead.
    Cost is exact milli-cents: grams times cents per kilogram."""
    require_positive(mass_g, "sand consumption mass")
    with store.audited(actor, "consume_sand", "mold", mold_code) as entry:
        mold = molds.get_mold(store, mold_code)
        molds.require_prepared(mold, "sand is consumed while the mold is prepared")
        batch = get_batch(store, batch_code)
        if batch["status"] != "active":
            raise ConflictError(f"sand batch {batch['code']} is {batch['status']}")
        latest = batch["latest_test"]
        if latest is None:
            raise ConflictError(f"sand batch {batch['code']} has no test; test it first")
        if latest["verdict"] != "in_spec":
            raise ConflictError(
                f"sand batch {batch['code']} latest test {latest['code']} is out of spec; "
                "mold preparation is blocked"
            )
        if mass_g > int(batch["stock_g"]):
            raise ConflictError(
                f"sand batch {batch['code']} holds {batch['stock_g']} g, cannot consume {mass_g} g"
            )
        judged = judge_test(batch, {key: int(latest[key]) for key, *_ in PROPERTIES})
        cost_mc = mass_g * int(batch["cost_cents_per_kg"])
        entry.code = mold["code"]
        entry.detail = f"batch={batch['code']} {mass_g}g test={latest['code']}"
        try:
            store.conn.execute(
                "INSERT INTO mold_sand_consumption (mold_id, batch_id, mass_g, "
                "cost_milli_cents, test_code, actor, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (mold["id"], batch["id"], mass_g, cost_mc, latest["code"], entry.actor, utc_now()),
            )
        except sqlite3.IntegrityError as exc:
            raise ConflictError(f"mold {mold['code']} already has sand consumption") from exc
        store.conn.execute(
            "UPDATE sand_batches SET stock_g = stock_g - ? WHERE id = ?", (mass_g, batch["id"])
        )
    return {
        "mold_code": mold["code"],
        "batch_code": batch["code"],
        "mass_g": mass_g,
        "cost_milli_cents": cost_mc,
        "cost_cents": cost_mc // 1000,
        "cost_remainder_milli_cents": cost_mc % 1000,
        "test_code": latest["code"],
        "warnings": judged["warnings"],
    }


def mold_sand_cost(store: Store, mold_code: str) -> dict[str, Any]:
    """Sand cost recorded for one mold, or a zero record when none was
    consumed (older molds predate sand tracking)."""
    mold = molds.get_mold(store, mold_code)
    row = store.one(
        "SELECT c.mass_g, c.cost_milli_cents, c.test_code, b.code AS batch_code "
        "FROM mold_sand_consumption c JOIN sand_batches b ON b.id = c.batch_id "
        "WHERE c.mold_id = ?",
        (mold["id"],),
    )
    if row is None:
        return {"mold_code": mold["code"], "batch_code": None, "mass_g": 0, "cost_cents": 0}
    row["mold_code"] = mold["code"]
    row["cost_cents"] = int(row["cost_milli_cents"]) // 1000
    row["cost_remainder_milli_cents"] = int(row["cost_milli_cents"]) % 1000
    return row

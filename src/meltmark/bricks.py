"""Refractory brick store: batches by kind and shape, drying
before issue, and reorder levels per batch.

Wet bricks spall in a hot lining, so issuing from a batch with
no recorded drying is refused. Stock is received minus issued,
and batches under their reorder level are reported."""

from typing import Any

from meltmark import specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Rows, Store
from meltmark.units import clean_code, date_or_today


def receive_batch(
    store: Store,
    actor: str | None,
    code: str,
    kind: str,
    quantity: int,
    shape: str = "",
    reorder_level: int = 0,
    received_on: str | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """Receive one batch of refractory bricks into store."""
    cleaned = clean_code(code, "batch code")
    if kind not in specs.BRICK_KINDS:
        raise ValidationError(f"kind must be one of {', '.join(specs.BRICK_KINDS)}")
    if quantity <= 0 or reorder_level < 0:
        raise ValidationError("quantity must be positive and reorder level not negative")
    store.insert_audited(
        actor,
        "brick_batch",
        cleaned,
        f"kind={kind} quantity={quantity}",
        "brick_batches",
        {
            "code": cleaned,
            "kind": kind,
            "shape": shape.strip(),
            "quantity": quantity,
            "reorder_level": reorder_level,
            "received_on": date_or_today(received_on, "received date"),
            "dried_on": None,
            "notes": notes.strip(),
        },
        "brick batch",
    )
    return get_batch(store, cleaned)


def _decorate(store: Store, rows: Rows) -> Rows:
    store.attach_children(rows, "brick_issues", "batch_id", "issues", "issued_on, code")
    for row in rows:
        issued = sum(int(i["quantity"]) for i in row["issues"])
        row["issued"] = issued
        row["stock"] = int(row["quantity"]) - issued
        row["dried"] = row["dried_on"] is not None
        row["below_reorder"] = row["stock"] <= int(row["reorder_level"])
    return rows


def get_batch(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code("SELECT * FROM brick_batches WHERE code = ?", code, "batch", "batch code")
    return _decorate(store, [row])[0]


def list_batches(store: Store, kind: str | None = None) -> Rows:
    rows = store.filtered(
        "SELECT * FROM brick_batches",
        [specs.member_filter("kind = ?", kind, specs.BRICK_KINDS, "kind")],
        "kind, shape, code",
    )
    return _decorate(store, rows)


def dry_batch(
    store: Store, actor: str | None, batch_code: str, dried_on: str | None = None
) -> dict[str, Any]:
    """Record drying so the batch may be issued."""
    batch = get_batch(store, batch_code)
    day = date_or_today(dried_on, "dried date")
    with store.audited(actor, "brick_batch_dried", "brick_batch", str(batch["code"])) as entry:
        entry.detail = f"dried_on={day}"
        store.conn.execute("UPDATE brick_batches SET dried_on = ? WHERE id = ?", (day, batch["id"]))
    return get_batch(store, str(batch["code"]))


def issue_bricks(
    store: Store,
    actor: str | None,
    code: str,
    batch_code: str,
    quantity: int,
    job_code: str = "",
    issued_on: str | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """Issue dried bricks to a lining job within stock."""
    if quantity <= 0:
        raise ValidationError("quantity must be positive")
    batch = get_batch(store, batch_code)
    if not batch["dried"]:
        raise ConflictError(f"batch {batch['code']} has no recorded drying")
    if quantity > int(batch["stock"]):
        raise ConflictError(f"only {batch['stock']} bricks in batch {batch['code']}")
    store.insert_audited(
        actor,
        "brick_issue",
        clean_code(code, "issue code"),
        f"batch={batch['code']} quantity={quantity}",
        "brick_issues",
        {
            "code": clean_code(code, "issue code"),
            "batch_id": batch["id"],
            "quantity": quantity,
            "job_code": job_code.strip(),
            "issued_on": date_or_today(issued_on, "issue date"),
            "notes": notes.strip(),
        },
        "brick issue",
    )
    return get_batch(store, str(batch["code"]))


def report(store: Store) -> dict[str, Any]:
    """Stock by kind, undried batches and reorder alerts."""
    batches = list_batches(store)
    return {
        "batches": len(batches),
        "stock": sum(int(b["stock"]) for b in batches),
        "undried": [b["code"] for b in batches if not b["dried"] and int(b["stock"]) > 0],
        "below_reorder": [
            {"code": b["code"], "stock": b["stock"], "reorder_level": b["reorder_level"]}
            for b in batches
            if b["below_reorder"]
        ],
        "by_kind": {
            kind: sum(int(b["stock"]) for b in batches if b["kind"] == kind)
            for kind in specs.BRICK_KINDS
        },
    }

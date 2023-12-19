"""Cost of quality: prevention, appraisal, internal failure and
external failure in exact cents. Entries are recorded against the
date the cost was incurred, optionally naming the customer and part
that caused it; a wrong entry is voided with a reason, never edited
or deleted, so a closed month can still be re-derived. Monthly
targets per bucket turn the report into a variance conversation:
failure cost falling while prevention rises is the story worth
telling, and the numbers here either show it or they do not."""

import re
from typing import Any

from meltmark import specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store, utc_now
from meltmark.units import clean_code, parse_date, require_non_negative, require_positive

_PERIOD = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")


def clean_period(period: str) -> str:
    """One calendar month as YYYY-MM; anything else is refused loudly."""
    cleaned = period.strip()
    if not _PERIOD.match(cleaned):
        raise ValidationError(f"period must be YYYY-MM, got {period!r}")
    return cleaned


def record_entry(
    store: Store,
    actor: str | None,
    code: str,
    category: str,
    amount_cents: int,
    incurred_on: str,
    subcategory: str = "other",
    customer_code: str = "",
    part_number: str = "",
    source_ref: str = "",
    notes: str = "",
) -> dict[str, Any]:
    bucket = specs.check_member(category, specs.COQ_CATEGORIES, "cost category")
    kind = specs.check_member(subcategory, specs.COQ_SUBCATEGORIES, "cost subcategory")
    require_positive(amount_cents, "quality cost amount")
    day = parse_date(incurred_on, "incurred date").isoformat()
    customer = clean_code(customer_code, "customer code") if customer_code.strip() else ""
    store.insert_audited(
        actor,
        "quality_cost_entry",
        clean_code(code, "entry code"),
        f"category={bucket} amount_cents={amount_cents} incurred={day}",
        "quality_cost_entries",
        {
            "code": clean_code(code, "entry code"),
            "category": bucket,
            "subcategory": kind,
            "amount_cents": amount_cents,
            "incurred_on": day,
            "customer_code": customer,
            "part_number": part_number.strip(),
            "source_ref": source_ref.strip(),
            "notes": notes.strip(),
        },
        "quality cost entry",
    )
    return get_entry(store, code)


def get_entry(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(
        "SELECT * FROM quality_cost_entries WHERE code = ?", code, "quality cost entry",
        "entry code",
    )  # fmt: skip
    row["conformance"] = row["category"] in specs.COQ_CONFORMANCE
    row["period"] = row["incurred_on"][:7]
    return row


def list_entries(
    store: Store,
    period: str | None = None,
    category: str | None = None,
    customer_code: str | None = None,
    status: str | None = None,
) -> list[dict[str, Any]]:
    rows = store.filtered(
        "SELECT * FROM quality_cost_entries",
        [
            ("substr(incurred_on, 1, 7) = ?", clean_period(period) if period else None),
            specs.member_filter("category = ?", category, specs.COQ_CATEGORIES, "category"),
            ("customer_code = ?", clean_code(customer_code, "customer code")
             if customer_code else None),
            specs.member_filter("status = ?", status, specs.COQ_ENTRY_STATUSES, "status"),
        ],
        "incurred_on, code",
    )  # fmt: skip
    for row in rows:
        row["conformance"] = row["category"] in specs.COQ_CONFORMANCE
        row["period"] = row["incurred_on"][:7]
    return rows


def void_entry(store: Store, actor: str | None, code: str, reason: str) -> dict[str, Any]:
    if not reason.strip():
        raise ValidationError("voiding a quality cost entry needs a reason")
    with store.audited(actor, "void", "quality_cost_entry", code) as entry:
        row = get_entry(store, code)
        entry.code = row["code"]
        entry.detail = f"reason={reason.strip()}"
        if row["status"] == "voided":
            raise ConflictError(f"quality cost entry {row['code']} is already voided")
        store.conn.execute(
            "UPDATE quality_cost_entries SET status = 'voided', void_reason = ? WHERE id = ?",
            (reason.strip(), row["id"]),
        )
    return get_entry(store, code)


def set_target(
    store: Store, actor: str | None, code: str, period: str, category: str, target_cents: int
) -> dict[str, Any]:
    month = clean_period(period)
    bucket = specs.check_member(category, specs.COQ_CATEGORIES, "cost category")
    require_non_negative(target_cents, "quality cost target")
    cleaned = clean_code(code, "target code")
    with store.audited(actor, "set_target", "quality_cost_target", cleaned) as entry:
        entry.detail = f"period={month} category={bucket} target_cents={target_cents}"
        existing = store.one(
            "SELECT id FROM quality_cost_targets WHERE period = ? AND category = ?",
            (month, bucket),
        )
        if existing is not None:
            store.conn.execute(
                "UPDATE quality_cost_targets SET target_cents = ?, code = ? WHERE id = ?",
                (target_cents, cleaned, existing["id"]),
            )
        else:
            store.conn.execute(
                "INSERT INTO quality_cost_targets (code, period, category, target_cents, "
                "actor, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                (cleaned, month, bucket, target_cents, entry.actor, utc_now()),
            )
    return get_target(store, month, bucket)


def get_target(store: Store, period: str, category: str) -> dict[str, Any]:
    month = clean_period(period)
    bucket = specs.check_member(category, specs.COQ_CATEGORIES, "cost category")
    row = store.one(
        "SELECT * FROM quality_cost_targets WHERE period = ? AND category = ?", (month, bucket)
    )
    if row is None:
        raise ConflictError(f"no quality cost target for {bucket} in {month}")
    return row


def _bucket_totals(store: Store, period: str) -> dict[str, int]:
    totals = {bucket: 0 for bucket in specs.COQ_CATEGORIES}
    for row in store.rows(
        "SELECT category, SUM(amount_cents) AS cents FROM quality_cost_entries "
        "WHERE substr(incurred_on, 1, 7) = ? AND status = 'recorded' GROUP BY category",
        (period,),
    ):
        totals[row["category"]] = int(row["cents"])
    return totals


def period_report(store: Store, period: str, sales_cents: int | None = None) -> dict[str, Any]:
    """One month by bucket, against target, with conformance and
    nonconformance split and cost as basis points of sales when the
    month's sales are supplied."""
    month = clean_period(period)
    if sales_cents is not None:
        require_positive(sales_cents, "sales amount")
    totals = _bucket_totals(store, month)
    targets = {
        row["category"]: int(row["target_cents"])
        for row in store.rows(
            "SELECT category, target_cents FROM quality_cost_targets WHERE period = ?",
            (month,),
        )
    }
    buckets = []
    for bucket in specs.COQ_CATEGORIES:
        target = targets.get(bucket)
        buckets.append(
            {
                "category": bucket,
                "conformance": bucket in specs.COQ_CONFORMANCE,
                "amount_cents": totals[bucket],
                "target_cents": target,
                "variance_cents": totals[bucket] - target if target is not None else None,
                "over_target": target is not None and totals[bucket] > target,
            }
        )
    total = sum(totals.values())
    conformance = sum(totals[b] for b in specs.COQ_CONFORMANCE)
    subcategories = store.rows(
        "SELECT subcategory, SUM(amount_cents) AS cents, COUNT(*) AS entries "
        "FROM quality_cost_entries WHERE substr(incurred_on, 1, 7) = ? "
        "AND status = 'recorded' GROUP BY subcategory ORDER BY cents DESC, subcategory",
        (month,),
    )
    return {
        "period": month,
        "buckets": buckets,
        "total_cents": total,
        "conformance_cents": conformance,
        "nonconformance_cents": total - conformance,
        "failure_share_bp": (total - conformance) * 10_000 // total if total else 0,
        "sales_cents": sales_cents,
        "cost_of_quality_bp": total * 10_000 // sales_cents if sales_cents else None,
        "subcategories": [
            {
                "subcategory": r["subcategory"],
                "amount_cents": int(r["cents"]),
                "entries": int(r["entries"]),
            }
            for r in subcategories
        ],
        "over_target_buckets": [b["category"] for b in buckets if b["over_target"]],
    }


def customer_report(store: Store, period: str | None = None) -> dict[str, Any]:
    """Failure cost by named customer; unnamed cost stays visible as
    its own line instead of being spread over customers it may not
    belong to."""
    month = clean_period(period) if period else None
    rows = store.rows(
        "SELECT customer_code, category, SUM(amount_cents) AS cents "
        "FROM quality_cost_entries WHERE status = 'recorded' "
        "AND (? IS NULL OR substr(incurred_on, 1, 7) = ?) "
        "GROUP BY customer_code, category ORDER BY customer_code, category",
        (month, month),
    )
    customers: dict[str, dict[str, Any]] = {}
    for row in rows:
        name = row["customer_code"] or "(unnamed)"
        entry = customers.setdefault(
            name, {"customer_code": name, "total_cents": 0, "failure_cents": 0, "buckets": {}}
        )
        entry["buckets"][row["category"]] = int(row["cents"])
        entry["total_cents"] += int(row["cents"])
        if row["category"] not in specs.COQ_CONFORMANCE:
            entry["failure_cents"] += int(row["cents"])
    ranked = sorted(customers.values(), key=lambda e: (-e["failure_cents"], e["customer_code"]))
    return {"period": month, "customers": ranked}


def trend(store: Store, months: int = 6) -> dict[str, Any]:
    """The last N months that carry entries, oldest first, each split
    conformance against failure so the direction is unmissable."""
    require_positive(months, "trend months")
    periods = [
        row["period"]
        for row in store.rows(
            "SELECT DISTINCT substr(incurred_on, 1, 7) AS period "
            "FROM quality_cost_entries WHERE status = 'recorded' "
            "ORDER BY period DESC LIMIT ?",
            (months,),
        )
    ]
    series = []
    for period in reversed(periods):
        totals = _bucket_totals(store, period)
        conformance = sum(totals[b] for b in specs.COQ_CONFORMANCE)
        series.append(
            {
                "period": period,
                **totals,
                "conformance_cents": conformance,
                "nonconformance_cents": sum(totals.values()) - conformance,
                "total_cents": sum(totals.values()),
            }
        )
    return {"months": series}

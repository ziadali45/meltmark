"""Layered process audits: short, frequent checks of the process as
it actually runs, layered from operator to executive. Each item is
judged conforming, nonconforming (with the immediate correction), or
not applicable. The report is completion by layer and the questions
that keep failing."""

from typing import Any

from meltmark import specs
from meltmark.errors import ValidationError
from meltmark.store import Store, utc_now
from meltmark.units import as_of_date, clean_code, clean_text, date_or_today, parse_date


def record_check(
    store: Store,
    actor: str | None,
    code: str,
    layer: str,
    area: str,
    auditor: str,
    checked_on: str | None = None,
) -> dict[str, Any]:
    code = clean_code(code, "check code")
    layer = specs.check_member(layer, specs.LPA_LAYERS, "lpa layer")
    area = specs.check_member(area, specs.AUDIT_AREAS, "audit area")
    with store.audited(actor, "lpa_check", "lpa_check", code) as entry:
        entry.detail = f"{layer} {area} by {auditor.strip()}"
        store.insert_unique(
            "INSERT INTO lpa_checks (code, layer, area, auditor, checked_on, "
            "actor, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                code, layer, area, clean_text(auditor, "auditor"),
                date_or_today(checked_on, "checked on"), entry.actor, utc_now(),
            ),
            "lpa check",
            code,
        )  # fmt: skip
    return get_check(store, code)


def get_check(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code("SELECT * FROM lpa_checks WHERE code = ?", code, "lpa check", "check code")
    row["items"] = store.rows(
        "SELECT * FROM lpa_items WHERE check_id = ? ORDER BY code", (row["id"],)
    )
    judged = [i for i in row["items"] if i["result"] != "not_applicable"]
    row["conformance_bp"] = (
        sum(1 for i in judged if i["result"] == "conforming") * 10_000 // len(judged)
        if judged
        else None
    )
    return row


def list_checks(
    store: Store, layer: str | None = None, area: str | None = None
) -> list[dict[str, Any]]:
    return store.filtered(
        "SELECT * FROM lpa_checks",
        [
            specs.member_filter("layer = ?", layer, specs.LPA_LAYERS, "lpa layer"),
            specs.member_filter("area = ?", area, specs.AUDIT_AREAS, "audit area"),
        ],
        "checked_on, code",
    )


def record_item(
    store: Store,
    actor: str | None,
    code: str,
    check_code: str,
    question: str,
    result: str,
    correction: str = "",
) -> dict[str, Any]:
    """Judge one item. A nonconforming item needs the immediate
    correction taken on the floor."""
    code = clean_code(code, "item code")
    result = specs.check_member(result, specs.LPA_RESULTS, "lpa result")
    if result == "nonconforming" and not correction.strip():
        raise ValidationError("a nonconforming item needs its immediate correction")
    with store.audited(actor, "lpa_item", "lpa_check", check_code) as entry:
        check = get_check(store, check_code)
        entry.code = check["code"]
        entry.detail = f"{result}: {question.strip()}"
        store.insert_unique(
            "INSERT INTO lpa_items (code, check_id, question, result, "
            "correction, actor, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                code, check["id"], clean_text(question, "question"), result,
                correction.strip(), entry.actor, utc_now(),
            ),
            "lpa item",
            code,
        )  # fmt: skip
    return get_check(store, check_code)


def lpa_report(store: Store, as_of: str | None = None) -> dict[str, Any]:
    """Checks in the last 30 days by layer, overall conformance, and
    the questions failing most often."""
    day = as_of_date(as_of)
    checks = list_checks(store)
    recent = [
        c for c in checks if 0 <= (day - parse_date(c["checked_on"], "checked on")).days <= 30
    ]
    items = store.rows(
        "SELECT i.*, c.layer, c.area FROM lpa_items i "
        "JOIN lpa_checks c ON c.id = i.check_id ORDER BY i.code"
    )
    judged = [i for i in items if i["result"] != "not_applicable"]
    failures: dict[str, int] = {}
    for item in items:
        if item["result"] == "nonconforming":
            failures[item["question"]] = failures.get(item["question"], 0) + 1
    return {
        "as_of": day.isoformat(),
        "checks_total": len(checks),
        "checks_last_30_days_by_layer": {
            layer: sum(1 for c in recent if c["layer"] == layer) for layer in specs.LPA_LAYERS
        },
        "layers_without_recent_check": [
            layer for layer in specs.LPA_LAYERS if not any(c["layer"] == layer for c in recent)
        ],
        "conformance_bp": (
            sum(1 for i in judged if i["result"] == "conforming") * 10_000 // len(judged)
            if judged
            else None
        ),
        "repeat_failures": sorted(question for question, count in failures.items() if count > 1),
        "nonconforming_items": [i["code"] for i in items if i["result"] == "nonconforming"],
    }

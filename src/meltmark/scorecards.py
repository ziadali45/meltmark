"""Customer scorecards: one card per customer per month with
weighted metric scores. Weights must sum to the whole and every
metric must be scored before publishing; the weighted score maps to
a letter grade. Published cards are frozen; improvement actions from
a card are tracked to closure with evidence."""

from typing import Any

from meltmark import customers, specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.quality_costs import clean_period
from meltmark.store import Rows, Store, utc_now
from meltmark.units import clean_code, parse_date


def grade_for(score_bp: int) -> str:
    if score_bp >= 9_000:
        return "A"
    if score_bp >= 8_000:
        return "B"
    if score_bp >= 7_000:
        return "C"
    return "D"


def create_scorecard(
    store: Store, actor: str | None, code: str, customer_code: str, period: str
) -> dict[str, Any]:
    cleaned_period = clean_period(period)
    customer = customers.get_customer(store, customer_code)
    cleaned = clean_code(code, "scorecard code")
    store.insert_audited(
        actor,
        "customer_scorecard",
        cleaned,
        f"customer={customer['code']} period={cleaned_period}",
        "customer_scorecards",
        {"code": cleaned, "customer_id": customer["id"], "period": cleaned_period},
        "customer scorecard",
    )
    return get_scorecard(store, cleaned)


_SELECT = (
    "SELECT s.*, c.code AS customer_code FROM customer_scorecards s "
    "JOIN customers c ON c.id = s.customer_id"
)


def _decorate(store: Store, rows: Rows) -> Rows:
    """Attach metrics and actions in two batched fetches and derive the
    weighted score from the attached metrics."""
    store.attach_children(rows, "scorecard_metrics", "scorecard_id", "metrics", "metric_kind")
    store.attach_children(rows, "scorecard_actions", "scorecard_id", "actions", "due_on, code")
    for row in rows:
        row["weight_total_bp"] = sum(int(m["weight_bp"]) for m in row["metrics"])
        if row["metrics"] and row["weight_total_bp"]:
            row["weighted_score_bp"] = (
                sum(int(m["score_bp"]) * int(m["weight_bp"]) for m in row["metrics"])
                // row["weight_total_bp"]
            )
            row["grade"] = grade_for(row["weighted_score_bp"])
        else:
            row["weighted_score_bp"] = None
            row["grade"] = None
    return rows


def get_scorecard(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(_SELECT + " WHERE s.code = ?", code, "customer scorecard", "scorecard code")
    return _decorate(store, [row])[0]


def set_metric(
    store: Store,
    actor: str | None,
    code: str,
    scorecard_code: str,
    metric_kind: str,
    score_bp: int,
    weight_bp: int,
    note: str = "",
) -> dict[str, Any]:
    kind = specs.check_member(metric_kind, specs.SCORECARD_METRICS, "scorecard metric")
    if not 0 <= score_bp <= 10_000:
        raise ValidationError(f"score must be 0..10000 bp, got {score_bp}")
    if not 1 <= weight_bp <= 10_000:
        raise ValidationError(f"weight must be 1..10000 bp, got {weight_bp}")
    cleaned = clean_code(code, "metric code")
    with store.audited(actor, "set_metric", "scorecard_metric", cleaned) as entry:
        card = get_scorecard(store, scorecard_code)
        if card["status"] == "published":
            raise ConflictError(f"scorecard {card['code']} is published and frozen")
        entry.detail = f"card={card['code']} metric={kind} score_bp={score_bp}"
        existing = store.one(
            "SELECT id FROM scorecard_metrics WHERE scorecard_id = ? AND metric_kind = ?",
            (card["id"], kind),
        )
        if existing is not None:
            store.conn.execute(
                "UPDATE scorecard_metrics SET code = ?, score_bp = ?, weight_bp = ?, "
                "note = ? WHERE id = ?",
                (cleaned, score_bp, weight_bp, note.strip(), existing["id"]),
            )
        else:
            store.insert_audited_row(
                entry,
                "scorecard_metrics",
                {
                    "code": cleaned,
                    "scorecard_id": card["id"],
                    "metric_kind": kind,
                    "score_bp": score_bp,
                    "weight_bp": weight_bp,
                    "note": note.strip(),
                },
                "scorecard metric",
                cleaned,
            )
    return get_scorecard(store, scorecard_code)


def publish_scorecard(
    store: Store, actor: str | None, code: str, published_on: str | None = None
) -> dict[str, Any]:
    stamp = parse_date(published_on, "published on").isoformat() if published_on else utc_now()[:10]
    with store.audited(actor, "publish", "customer_scorecard", code) as entry:
        card = get_scorecard(store, code)
        entry.code = card["code"]
        if card["status"] == "published":
            raise ConflictError(f"scorecard {card['code']} is already published")
        scored = {m["metric_kind"] for m in card["metrics"]}
        missing = [kind for kind in specs.SCORECARD_METRICS if kind not in scored]
        if missing:
            raise ConflictError(
                f"scorecard {card['code']} is missing metrics: {', '.join(missing)}"
            )
        if card["weight_total_bp"] != 10_000:
            raise ConflictError(
                f"scorecard {card['code']} weights sum to {card['weight_total_bp']} bp, not 10000"
            )
        entry.detail = f"score_bp={card['weighted_score_bp']} grade={card['grade']}"
        store.conn.execute(
            "UPDATE customer_scorecards SET status = 'published', published_on = ? WHERE id = ?",
            (stamp, card["id"]),
        )
    return get_scorecard(store, code)


def add_action(
    store: Store,
    actor: str | None,
    code: str,
    scorecard_code: str,
    description: str,
    owner: str = "",
    due_on: str | None = None,
) -> dict[str, Any]:
    due = parse_date(due_on, "due date").isoformat() if due_on else None
    cleaned = clean_code(code, "scorecard action code")
    with store.audited(actor, "create", "scorecard_action", cleaned) as entry:
        card = get_scorecard(store, scorecard_code)
        entry.detail = f"card={card['code']} owner={owner.strip()}"
        store.insert_audited_row(
            entry,
            "scorecard_actions",
            {
                "code": cleaned,
                "scorecard_id": card["id"],
                "description": description.strip(),
                "owner": owner.strip(),
                "due_on": due,
            },
            "scorecard action",
            cleaned,
        )
    return get_scorecard(store, scorecard_code)


def close_action(
    store: Store, actor: str | None, code: str, status: str, evidence: str = ""
) -> dict[str, Any]:
    wanted = specs.check_member(status, specs.SCORECARD_ACTION_STATUSES, "action status")
    if wanted == "open":
        raise ConflictError("closing an action needs done or waived")
    if wanted == "done" and not evidence.strip():
        raise ConflictError("a done scorecard action needs evidence")
    with store.audited(actor, "close", "scorecard_action", code) as entry:
        row = store.by_code(
            "SELECT a.*, s.code AS scorecard_code FROM scorecard_actions a "
            "JOIN customer_scorecards s ON s.id = a.scorecard_id WHERE a.code = ?",
            code, "scorecard action", "scorecard action code",
        )  # fmt: skip
        entry.code = row["code"]
        if row["status"] != "open":
            raise ConflictError(f"scorecard action {row['code']} is {row['status']}")
        store.conn.execute(
            "UPDATE scorecard_actions SET status = ?, evidence = ? WHERE id = ?",
            (wanted, evidence.strip(), row["id"]),
        )
    return get_scorecard(store, row["scorecard_code"])


def list_scorecards(
    store: Store, customer_code: str | None = None, status: str | None = None
) -> Rows:
    customer_id = customers.get_customer(store, customer_code)["id"] if customer_code else None
    rows = store.filtered(
        _SELECT,
        [
            ("s.customer_id = ?", customer_id),
            specs.member_filter("s.status = ?", status, specs.SCORECARD_STATUSES, "status"),
        ],
        "s.period DESC, s.code",
    )
    return _decorate(store, rows)


def customer_trend(store: Store, customer_code: str) -> dict[str, Any]:
    cards = [c for c in list_scorecards(store, customer_code) if c["status"] == "published"]
    cards.sort(key=lambda c: c["period"])
    series = [
        {"period": c["period"], "weighted_score_bp": c["weighted_score_bp"], "grade": c["grade"]}
        for c in cards
    ]
    delta = None
    if len(series) >= 2:
        delta = int(series[-1]["weighted_score_bp"]) - int(series[-2]["weighted_score_bp"])
    return {"customer_code": customer_code, "series": series, "latest_delta_bp": delta}


def scorecard_report(store: Store, as_of: str | None = None) -> dict[str, Any]:
    today = parse_date(as_of, "as of").isoformat() if as_of else utc_now()[:10]
    published = list_scorecards(store, status="published")
    latest: dict[str, dict[str, Any]] = {}
    for card in published:
        current = latest.get(card["customer_code"])
        if current is None or card["period"] > current["period"]:
            latest[card["customer_code"]] = card
    overdue = store.rows(
        "SELECT a.*, s.code AS scorecard_code FROM scorecard_actions a "
        "JOIN customer_scorecards s ON s.id = a.scorecard_id "
        "WHERE a.status = 'open' AND a.due_on IS NOT NULL AND a.due_on < ? "
        "ORDER BY a.due_on, a.code",
        (today,),
    )
    return {
        "as_of": today,
        "latest_by_customer": [
            {
                "customer_code": card["customer_code"],
                "period": card["period"],
                "weighted_score_bp": card["weighted_score_bp"],
                "grade": card["grade"],
            }
            for card in sorted(latest.values(), key=lambda c: int(c["weighted_score_bp"] or 0))
        ],
        "draft_cards": len(list_scorecards(store, status="draft")),
        "overdue_actions": overdue,
    }

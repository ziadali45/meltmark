"""Customer scorecards: one card per customer per month with
weighted metric scores. Weights must sum to the whole and every
metric must be scored before publishing; the weighted score maps to
a letter grade. Published cards are frozen; improvement actions from
a card are tracked to closure with evidence."""

from typing import Any

from meltmark import customers, specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.quality_costs import clean_period
from meltmark.store import Store, utc_now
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


def get_scorecard(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(
        "SELECT s.*, c.code AS customer_code FROM customer_scorecards s "
        "JOIN customers c ON c.id = s.customer_id WHERE s.code = ?",
        code, "customer scorecard", "scorecard code",
    )  # fmt: skip
    row["metrics"] = store.rows(
        "SELECT * FROM scorecard_metrics WHERE scorecard_id = ? ORDER BY metric_kind",
        (row["id"],),
    )
    row["actions"] = store.rows(
        "SELECT * FROM scorecard_actions WHERE scorecard_id = ? ORDER BY due_on, code",
        (row["id"],),
    )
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
    return row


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

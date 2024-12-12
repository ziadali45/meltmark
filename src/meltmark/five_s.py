"""5S workplace audits: five pillars scored 0..5 each against a
target percentage recorded on the audit.

Closing requires every pillar scored exactly once; the total out
of 25, its basis-point share and the weakest pillar all derive
from the pillar scores, never typed separately."""

from typing import Any

from meltmark import specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Rows, Store, utc_now
from meltmark.units import clean_code, clean_text, date_or_today


def create_audit(
    store: Store,
    actor: str | None,
    code: str,
    area: str,
    auditor: str,
    audited_on: str | None = None,
    target_bp: int = 8_000,
    notes: str = "",
) -> dict[str, Any]:
    """Open a 5S audit for one workplace area."""
    cleaned = clean_code(code, "audit code")
    place = clean_text(area, "audit area")
    who = clean_text(auditor, "auditor")
    if not 0 <= target_bp <= 10_000:
        raise ValidationError(f"target must be 0..10000 bp, got {target_bp}")
    day = date_or_today(audited_on, "audited on")
    with store.audited(actor, "create", "five_s_audit", cleaned) as entry:
        entry.detail = f"area={place} auditor={who}"
        store.insert_unique(
            "INSERT INTO five_s_audits (code, area, audited_on, auditor, target_bp, "
            "notes, actor, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (cleaned, place, day, who, target_bp, notes.strip(), entry.actor, utc_now()),
            "five-s audit",
            cleaned,
        )
    return get_audit(store, cleaned)


def _decorate(store: Store, rows: Rows) -> Rows:
    store.attach_children(rows, "five_s_scores", "audit_id", "scores", "pillar")
    for row in rows:
        scores = row["scores"]
        total = sum(int(s["score"]) for s in scores)
        row["scored_pillars"] = len(scores)
        row["derived_total"] = total
        row["score_bp"] = total * 10_000 // 25 if scores else None
        row["meets_target"] = bool(scores) and total * 10_000 // 25 >= int(row["target_bp"])
        row["weakest_pillar"] = (
            min(scores, key=lambda s: (int(s["score"]), str(s["pillar"])))["pillar"]
            if scores
            else None
        )
    return rows


def get_audit(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(
        "SELECT * FROM five_s_audits WHERE code = ?", code, "five-s audit", "audit code"
    )
    return _decorate(store, [row])[0]


def list_audits(store: Store, area: str | None = None, status: str | None = None) -> Rows:
    rows = store.filtered(
        "SELECT * FROM five_s_audits",
        [
            ("area = ?", area.strip() if area else None),
            specs.member_filter("status = ?", status, specs.FIVE_S_STATUSES, "status"),
        ],
        "audited_on DESC, code",
    )
    return _decorate(store, rows)


def record_score(
    store: Store,
    actor: str | None,
    code: str,
    audit_code: str,
    pillar: str,
    score: int,
    findings: str = "",
) -> dict[str, Any]:
    """Score one pillar 0..5 on an open audit, once per pillar."""
    cleaned = clean_code(code, "score code")
    chosen = specs.check_member(pillar, specs.FIVE_S_PILLARS, "pillar")
    if not 0 <= score <= 5:
        raise ValidationError(f"pillar score must be 0..5, got {score}")
    with store.audited(actor, "record_score", "five_s_audit", audit_code) as entry:
        audit = get_audit(store, audit_code)
        entry.code = audit["code"]
        if audit["status"] != "open":
            raise ConflictError(f"audit {audit['code']} is closed; scores are closed")
        if any(str(s["pillar"]) == chosen for s in audit["scores"]):
            raise ConflictError(f"audit {audit['code']} already scores {chosen}")
        entry.detail = f"pillar={chosen} score={score}"
        store.insert_unique(
            "INSERT INTO five_s_scores (code, audit_id, pillar, score, findings, "
            "actor, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (cleaned, audit["id"], chosen, score, findings.strip(), entry.actor, utc_now()),
            "five-s score",
            cleaned,
        )
    return get_audit(store, audit_code)


def close_audit(store: Store, actor: str | None, code: str) -> dict[str, Any]:
    """Close an audit once every pillar is scored, recording the
    derived total out of 25."""
    with store.audited(actor, "close", "five_s_audit", code) as entry:
        audit = get_audit(store, code)
        entry.code = audit["code"]
        if audit["status"] != "open":
            raise ConflictError(f"audit {audit['code']} is already closed")
        scored = {str(s["pillar"]) for s in audit["scores"]}
        missing = [p for p in specs.FIVE_S_PILLARS if p not in scored]
        if missing:
            raise ConflictError(
                f"audit {audit['code']} is missing pillar scores: {', '.join(missing)}"
            )
        entry.detail = f"total={audit['derived_total']}/25 score_bp={audit['score_bp']}"
        store.conn.execute(
            "UPDATE five_s_audits SET status = 'closed', total_score = ? WHERE id = ?",
            (audit["derived_total"], audit["id"]),
        )
    return get_audit(store, code)


def five_s_report(store: Store) -> dict[str, Any]:
    """Closed audits by area with mean score and target attainment,
    plus the weakest pillar across all closed audits."""
    totals = store.aggregate(
        "SELECT COUNT(*) AS audits, SUM(status = 'closed') AS closed, "
        "COALESCE(AVG(total_score), 0) AS avg_total FROM five_s_audits"
    )
    by_area = store.rows(
        "SELECT area, COUNT(*) AS audits, "
        "CAST(AVG(total_score) * 400 AS INTEGER) AS avg_score_bp "
        "FROM five_s_audits WHERE status = 'closed' "
        "GROUP BY area ORDER BY avg_score_bp, area"
    )
    weakest = store.one(
        "SELECT s.pillar, CAST(AVG(s.score) * 1000 AS INTEGER) AS avg_milli "
        "FROM five_s_scores s JOIN five_s_audits a ON a.id = s.audit_id "
        "WHERE a.status = 'closed' GROUP BY s.pillar "
        "ORDER BY avg_milli, s.pillar LIMIT 1"
    )
    closed = int(totals["closed"] or 0)
    return {
        "audits": int(totals["audits"]),
        "closed": closed,
        "avg_total_milli": int(float(totals["avg_total"]) * 1000) if closed else 0,
        "by_area": by_area,
        "weakest_pillar": weakest,
    }

"""APQP timing milestones: planned dates against forecast and
actual landings, so programme slippage is a measured number of
days rather than an impression in a review meeting."""

from typing import Any

from meltmark.errors import ConflictError
from meltmark.store import Rows, Store
from meltmark.units import clean_code, clean_text, parse_date


def _programme_ref(store: Store, programme_code: str) -> tuple[int, str]:
    row = store.by_code(
        "SELECT id, code FROM apqp_programmes WHERE code = ?",
        programme_code,
        "apqp programme",
        "programme code",
    )
    return int(row["id"]), str(row["code"])


def add_milestone(
    store: Store,
    actor: str | None,
    code: str,
    programme_code: str,
    title: str,
    planned_on: str,
    forecast_on: str | None = None,
) -> dict[str, Any]:
    cleaned = clean_code(code, "milestone code")
    heading = clean_text(title, "milestone title")
    planned = parse_date(planned_on, "planned date").isoformat()
    forecast = parse_date(forecast_on, "forecast date").isoformat() if forecast_on else None
    with store.audited(actor, "create", "apqp_milestone", cleaned) as entry:
        programme_id, programme = _programme_ref(store, programme_code)
        entry.detail = f"programme={programme} planned={planned}"
        store.insert_audited_row(
            entry,
            "apqp_milestones",
            {
                "code": cleaned,
                "programme_id": programme_id,
                "title": heading,
                "planned_on": planned,
                "forecast_on": forecast,
            },
            "apqp milestone",
            cleaned,
        )
    return get_milestone(store, cleaned)


def _slippage(row: dict[str, Any]) -> dict[str, Any]:
    planned = parse_date(row["planned_on"], "planned date")
    judged = row["actual_on"] or row["forecast_on"]
    row["slippage_days"] = (parse_date(judged, "milestone date") - planned).days if judged else None
    return row


def get_milestone(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(
        "SELECT m.*, p.code AS programme_code FROM apqp_milestones m "
        "JOIN apqp_programmes p ON p.id = m.programme_id WHERE m.code = ?",
        code,
        "apqp milestone",
        "milestone code",
    )
    return _slippage(row)


def reforecast_milestone(
    store: Store, actor: str | None, code: str, forecast_on: str
) -> dict[str, Any]:
    forecast = parse_date(forecast_on, "forecast date").isoformat()
    with store.audited(actor, "reforecast", "apqp_milestone", code) as entry:
        row = get_milestone(store, code)
        entry.code = row["code"]
        entry.detail = f"forecast={forecast} planned={row['planned_on']}"
        if row["actual_on"]:
            raise ConflictError(f"milestone {row['code']} already landed {row['actual_on']}")
        store.conn.execute(
            "UPDATE apqp_milestones SET forecast_on = ? WHERE id = ?", (forecast, row["id"])
        )
    return get_milestone(store, code)


def complete_milestone(
    store: Store, actor: str | None, code: str, actual_on: str | None = None
) -> dict[str, Any]:
    actual = parse_date(actual_on, "actual date").isoformat() if actual_on else None
    with store.audited(actor, "complete", "apqp_milestone", code) as entry:
        row = get_milestone(store, code)
        entry.code = row["code"]
        if row["actual_on"]:
            raise ConflictError(f"milestone {row['code']} already landed {row['actual_on']}")
        store.conn.execute(
            "UPDATE apqp_milestones SET actual_on = COALESCE(?, date('now')) WHERE id = ?",
            (actual, row["id"]),
        )
        entry.detail = f"planned={row['planned_on']}"
    return get_milestone(store, code)


def list_milestones(store: Store, programme_code: str | None = None) -> Rows:
    programme_id = _programme_ref(store, programme_code)[0] if programme_code else None
    rows = store.filtered(
        "SELECT m.*, p.code AS programme_code FROM apqp_milestones m "
        "JOIN apqp_programmes p ON p.id = m.programme_id",
        [("m.programme_id = ?", programme_id)],
        "m.planned_on, m.code",
    )
    return [_slippage(row) for row in rows]

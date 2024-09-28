"""Heat-treatment furnace qualification: a furnace is qualified for
a cycle type until an expiry date, at a setpoint with a tolerance.
Temperature-uniformity and system-accuracy surveys pass only when
the measured band sits inside tolerance; a failed survey suspends
the qualification until a passing re-survey, and expiry is reported
before it bites."""

from typing import Any

from meltmark import specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Rows, Store, utc_now
from meltmark.units import clean_code, clean_text, parse_date, require_positive


def qualify(
    store: Store,
    actor: str | None,
    code: str,
    asset_code: str,
    cycle_type: str,
    setpoint_c: int,
    tolerance_c: int,
    qualified_on: str,
    expires_on: str,
) -> dict[str, Any]:
    cycle = specs.check_member(cycle_type, specs.HT_CYCLE_TYPES, "cycle type")
    require_positive(setpoint_c, "setpoint")
    require_positive(tolerance_c, "tolerance")
    start = parse_date(qualified_on, "qualified on")
    expiry = parse_date(expires_on, "expires on")
    if expiry <= start:
        raise ValidationError("qualification expires before it starts")
    cleaned = clean_code(code, "qualification code")
    with store.audited(actor, "qualify", "ht_qualification", cleaned) as entry:
        entry.detail = f"asset={asset_code} cycle={cycle} expires={expiry.isoformat()}"
        existing = store.one(
            "SELECT id FROM ht_qualifications WHERE asset_code = ? AND cycle_type = ?",
            (asset_code.strip(), cycle),
        )
        values = {
            "code": cleaned,
            "asset_code": clean_text(asset_code, "asset code"),
            "cycle_type": cycle,
            "status": "qualified",
            "qualified_on": start.isoformat(),
            "expires_on": expiry.isoformat(),
            "setpoint_c": setpoint_c,
            "tolerance_c": tolerance_c,
        }
        if existing is not None:
            store.conn.execute(
                "UPDATE ht_qualifications SET code = ?, status = 'qualified', "
                "qualified_on = ?, expires_on = ?, setpoint_c = ?, "
                "tolerance_c = ? WHERE id = ?",
                (
                    cleaned,
                    start.isoformat(),
                    expiry.isoformat(),
                    setpoint_c,
                    tolerance_c,
                    existing["id"],
                ),
            )
        else:
            store.insert_audited_row(
                entry, "ht_qualifications", values, "ht qualification", cleaned
            )
    return get_qualification(store, cleaned)


def _decorate(store: Store, rows: Rows) -> Rows:
    store.attach_children(
        rows, "ht_surveys", "qualification_id", "surveys", "surveyed_on DESC, code"
    )
    return rows


def get_qualification(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(
        "SELECT * FROM ht_qualifications WHERE code = ?", code, "ht qualification",
        "qualification code",
    )  # fmt: skip
    return _decorate(store, [row])[0]


def record_survey(
    store: Store,
    actor: str | None,
    code: str,
    qualification_code: str,
    survey_kind: str,
    measured_min_c: int,
    measured_max_c: int,
    surveyed_on: str | None = None,
    surveyor: str = "",
) -> dict[str, Any]:
    kind = specs.check_member(survey_kind, specs.HT_SURVEY_KINDS, "survey kind")
    if measured_max_c < measured_min_c:
        raise ValidationError("measured maximum is below the minimum")
    stamp = parse_date(surveyed_on, "surveyed on").isoformat() if surveyed_on else utc_now()[:10]
    cleaned = clean_code(code, "survey code")
    with store.audited(actor, "survey", "ht_survey", cleaned) as entry:
        qual = get_qualification(store, qualification_code)
        if qual["status"] == "withdrawn":
            raise ConflictError(f"qualification {qual['code']} is withdrawn")
        setpoint = int(qual["setpoint_c"])
        tolerance = int(qual["tolerance_c"])
        passed = measured_min_c >= setpoint - tolerance and measured_max_c <= setpoint + tolerance
        result = "pass" if passed else "fail"
        entry.detail = f"qual={qual['code']} kind={kind} result={result}"
        store.insert_audited_row(
            entry,
            "ht_surveys",
            {
                "code": cleaned,
                "qualification_id": qual["id"],
                "survey_kind": kind,
                "surveyed_on": stamp,
                "setpoint_c": setpoint,
                "measured_min_c": measured_min_c,
                "measured_max_c": measured_max_c,
                "result": result,
                "surveyor": surveyor.strip(),
            },
            "ht survey",
            cleaned,
        )
        new_status = "qualified" if passed else "suspended"
        store.conn.execute(
            "UPDATE ht_qualifications SET status = ? WHERE id = ?",
            (new_status, qual["id"]),
        )
    return get_qualification(store, qualification_code)


def withdraw_qualification(store: Store, actor: str | None, code: str) -> dict[str, Any]:
    with store.audited(actor, "withdraw", "ht_qualification", code) as entry:
        qual = get_qualification(store, code)
        entry.code = qual["code"]
        if qual["status"] == "withdrawn":
            raise ConflictError(f"qualification {qual['code']} is already withdrawn")
        store.conn.execute(
            "UPDATE ht_qualifications SET status = 'withdrawn' WHERE id = ?",
            (qual["id"],),
        )
    return get_qualification(store, code)


def list_qualifications(
    store: Store, asset_code: str | None = None, status: str | None = None
) -> Rows:
    rows = store.filtered(
        "SELECT * FROM ht_qualifications",
        [
            ("asset_code = ?", asset_code.strip() if asset_code else None),
            specs.member_filter("status = ?", status, specs.HT_QUAL_STATUSES, "status"),
        ],
        "asset_code, cycle_type",
    )
    return _decorate(store, rows)


def require_qualified(
    store: Store, asset_code: str, cycle_type: str, as_of: str | None = None
) -> dict[str, Any]:
    """Gate for running a cycle: qualified, not suspended, not past
    expiry on the day in question."""
    cycle = specs.check_member(cycle_type, specs.HT_CYCLE_TYPES, "cycle type")
    today = parse_date(as_of, "as of") if as_of else parse_date(utc_now()[:10], "today")
    row = store.one(
        "SELECT * FROM ht_qualifications WHERE asset_code = ? AND cycle_type = ?",
        (asset_code.strip(), cycle),
    )
    if row is None:
        raise ConflictError(f"{asset_code} has no {cycle} qualification")
    if row["status"] != "qualified":
        raise ConflictError(f"{asset_code} {cycle} qualification is {row['status']}")
    if parse_date(row["expires_on"], "expires on") < today:
        raise ConflictError(f"{asset_code} {cycle} qualification expired on {row['expires_on']}")
    return get_qualification(store, row["code"])


def qualification_report(
    store: Store, as_of: str | None = None, warn_days: int = 30
) -> dict[str, Any]:
    today = parse_date(as_of, "as of") if as_of else parse_date(utc_now()[:10], "today")
    require_positive(warn_days, "warning window")
    quals = list_qualifications(store)
    expiring = []
    expired = []
    for qual in quals:
        if qual["status"] == "withdrawn":
            continue
        expiry = parse_date(qual["expires_on"], "expires on")
        days_left = (expiry - today).days
        if days_left < 0:
            expired.append(qual["code"])
        elif days_left <= warn_days:
            expiring.append({"code": qual["code"], "days_left": days_left})
    return {
        "as_of": today.isoformat(),
        "qualifications": [
            {
                "code": q["code"],
                "asset_code": q["asset_code"],
                "cycle_type": q["cycle_type"],
                "status": q["status"],
                "expires_on": q["expires_on"],
                "surveys": len(q["surveys"]),
            }
            for q in quals
        ],
        "suspended": [q["code"] for q in quals if q["status"] == "suspended"],
        "expiring_soon": expiring,
        "expired": expired,
    }

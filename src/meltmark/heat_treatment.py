"""Heat-treatment furnace qualification: a furnace is qualified for
a cycle type until an expiry date, at a setpoint with a tolerance.
Temperature-uniformity and system-accuracy surveys pass only when
the measured band sits inside tolerance; a failed survey suspends
the qualification until a passing re-survey, and expiry is reported
before it bites."""

from typing import Any

from meltmark import specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store, utc_now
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


def get_qualification(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(
        "SELECT * FROM ht_qualifications WHERE code = ?", code, "ht qualification",
        "qualification code",
    )  # fmt: skip
    row["surveys"] = store.rows(
        "SELECT * FROM ht_surveys WHERE qualification_id = ? ORDER BY surveyed_on DESC, code",
        (row["id"],),
    )
    return row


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

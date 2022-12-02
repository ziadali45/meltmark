"""Safety and permits: incidents and near misses, the permit register,
emissions readings against limits, and PPE/equipment inspections.

The one hard block is domain-true: an expired or suspended permit linked
to a furnace blocks melting on that furnace. Everything else is tracked
and reported with expiry and overdue alerts, not invented interlocks."""

from typing import Any

from meltmark import specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store, utc_now
from meltmark.units import (
    as_of_date,
    clean_code,
    clean_text,
    parse_date,
    parse_moment,
    require_non_negative,
    require_positive,
)


def record_incident(
    store: Store,
    actor: str | None,
    code: str,
    kind: str,
    severity: str,
    description: str,
    occurred_at: str | None = None,
    location: str = "",
    employee_code: str = "",
) -> dict[str, Any]:
    code = clean_code(code, "incident code")
    kind = specs.check_member(kind, specs.INCIDENT_KINDS, "incident kind")
    severity = specs.check_member(severity, specs.INCIDENT_SEVERITIES, "severity")
    description = clean_text(description, "incident description")
    stamp = parse_moment(occurred_at, "occurred at").isoformat() if occurred_at else utc_now()
    with store.audited(actor, "record", "incident", code) as entry:
        entry.detail = f"{kind} severity={severity}"
        store.insert_unique(
            "INSERT INTO incidents (code, kind, severity, occurred_at, location, "
            "description, employee_code, actor, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                code,
                kind,
                severity,
                stamp,
                location.strip(),
                description,
                employee_code.strip().upper(),
                entry.actor,
                utc_now(),
            ),
            "incident",
            code,
        )
    return get_incident(store, code)


def get_incident(store: Store, code: str) -> dict[str, Any]:
    code = clean_code(code, "incident code")
    return store.one_or_raise("SELECT * FROM incidents WHERE code = ?", (code,), "incident", code)


def update_incident(
    store: Store,
    actor: str | None,
    code: str,
    status: str,
    corrective_action: str = "",
) -> dict[str, Any]:
    """Move an incident open -> investigating -> closed. Closing needs a
    corrective action on record; closed incidents are final."""
    status = specs.check_member(status, specs.INCIDENT_STATUSES, "status")
    with store.audited(actor, "update", "incident", code) as entry:
        incident = get_incident(store, code)
        if incident["status"] == "closed":
            raise ConflictError(f"incident {incident['code']} is closed")
        action = corrective_action.strip() or incident["corrective_action"]
        if status == "closed" and not action:
            raise ValidationError("closing an incident needs a corrective action")
        entry.code = incident["code"]
        entry.detail = f"{incident['status']} -> {status}"
        store.conn.execute(
            "UPDATE incidents SET status = ?, corrective_action = ?, "
            "closed_at = CASE WHEN ? = 'closed' THEN ? ELSE closed_at END WHERE id = ?",
            (status, action, status, utc_now(), incident["id"]),
        )
    return get_incident(store, code)


def create_permit(
    store: Store,
    actor: str | None,
    code: str,
    name: str,
    kind: str,
    valid_from: str,
    expires_on: str,
    issuer: str = "",
    asset_kind: str = "",
    asset_code: str = "",
) -> dict[str, Any]:
    """Register a permit. Linking it to a furnace (asset_kind='furnace')
    makes its expiry block melting there; unlinked permits only report."""
    code = clean_code(code, "permit code")
    name = clean_text(name, "permit name")
    kind = specs.check_member(kind, specs.PERMIT_KINDS, "permit kind")
    start = parse_date(valid_from, "valid from")
    expiry = parse_date(expires_on, "expires on")
    if expiry < start:
        raise ValidationError("permit expiry is before its start")
    if bool(asset_kind.strip()) != bool(asset_code.strip()):
        raise ValidationError("asset kind and asset code must be given together")
    if asset_kind.strip() and asset_kind.strip().lower() not in specs.ASSET_KINDS:
        raise ValidationError(
            f"asset kind must be one of {', '.join(specs.ASSET_KINDS)}; got {asset_kind!r}"
        )
    with store.audited(actor, "create", "permit", code) as entry:
        entry.detail = f"{kind} expires={expiry.isoformat()}"
        store.insert_unique(
            "INSERT INTO permits (code, name, kind, issuer, valid_from, expires_on, "
            "asset_kind, asset_code, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                code,
                name,
                kind,
                issuer.strip(),
                start.isoformat(),
                expiry.isoformat(),
                asset_kind.strip().lower(),
                asset_code.strip().upper(),
                utc_now(),
            ),
            "permit",
            code,
        )
    return get_permit(store, code)


def get_permit(store: Store, code: str) -> dict[str, Any]:
    code = clean_code(code, "permit code")
    return store.one_or_raise("SELECT * FROM permits WHERE code = ?", (code,), "permit", code)


def list_incidents(
    store: Store, status: str | None = None, kind: str | None = None
) -> list[dict[str, Any]]:
    return store.filtered(
        "SELECT * FROM incidents",
        [
            specs.member_filter("status = ?", status, specs.INCIDENT_STATUSES, "status"),
            specs.member_filter("kind = ?", kind, specs.INCIDENT_KINDS, "incident kind"),
        ],
        "occurred_at, code",
    )


def permit_state(permit: dict[str, Any], as_of: str | None = None) -> str:
    """expired, expiring_soon (within 30 days), not_yet_valid, suspended,
    revoked, or active, judged against the report date."""
    if permit["status"] != "active":
        return str(permit["status"])
    day = as_of_date(as_of)
    if parse_date(permit["valid_from"], "valid from") > day:
        return "not_yet_valid"
    expiry = parse_date(permit["expires_on"], "expires on")
    if expiry < day:
        return "expired"
    if (expiry - day).days <= 30:
        return "expiring_soon"
    return "active"


def list_permits(
    store: Store, as_of: str | None = None, kind: str | None = None
) -> list[dict[str, Any]]:
    rows = store.filtered(
        "SELECT * FROM permits",
        [specs.member_filter("kind = ?", kind, specs.PERMIT_KINDS, "permit kind")],
        "expires_on, code",
    )
    for row in rows:
        row["state"] = permit_state(row, as_of)
    return rows


def set_permit_status(store: Store, actor: str | None, code: str, status: str) -> dict[str, Any]:
    status = specs.check_member(status, specs.PERMIT_STATUSES, "status")
    with store.audited(actor, "set_status", "permit", code) as entry:
        permit = get_permit(store, code)
        if permit["status"] == status:
            raise ConflictError(f"permit {permit['code']} is already {status}")
        store.conn.execute("UPDATE permits SET status = ? WHERE id = ?", (status, permit["id"]))
        entry.code, entry.detail = permit["code"], f"status={status}"
    return get_permit(store, code)


def blocking_permit(
    store: Store, asset_kind: str, asset_code: str, as_of: str | None = None
) -> dict[str, Any] | None:
    """The permit that blocks operating an asset, if any: a linked permit
    that is expired, suspended or revoked. No linked permit, no block."""
    rows = store.rows(
        "SELECT * FROM permits WHERE asset_kind = ? AND asset_code = ? ORDER BY code",
        (asset_kind.strip().lower(), asset_code.strip().upper()),
    )
    for row in rows:
        state = permit_state(row, as_of)
        if state in ("expired", "suspended", "revoked"):
            row["state"] = state
            return row
    return None


def record_emissions(
    store: Store,
    actor: str | None,
    code: str,
    pollutant: str,
    measured_milli: int,
    limit_milli: int,
    unit: str = "mg/m3",
    permit_code: str | None = None,
    taken_at: str | None = None,
) -> dict[str, Any]:
    """One stack reading in milli-units against its limit; the verdict is
    computed and stored, over-limit readings stay visible in reports."""
    code = clean_code(code, "emissions code")
    pollutant = clean_text(pollutant, "pollutant")
    require_non_negative(measured_milli, "measured emissions")
    require_positive(limit_milli, "emissions limit")
    verdict = "over_limit" if measured_milli > limit_milli else "within_limit"
    stamp = parse_moment(taken_at, "taken at").isoformat() if taken_at else utc_now()
    with store.audited(actor, "record_emissions", "permit", permit_code or code) as entry:
        permit_id = get_permit(store, permit_code)["id"] if permit_code else None
        entry.code = permit_code.upper() if permit_code else code
        entry.detail = f"{code} {pollutant} {measured_milli}/{limit_milli} {verdict}"
        store.insert_unique(
            "INSERT INTO emissions_readings (code, permit_id, pollutant, measured_milli, "
            "limit_milli, unit, verdict, taken_at, actor, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                code,
                permit_id,
                pollutant,
                measured_milli,
                limit_milli,
                unit.strip() or "mg/m3",
                verdict,
                stamp,
                entry.actor,
                utc_now(),
            ),
            "emissions reading",
            code,
        )
    return get_emissions(store, code)


def get_emissions(store: Store, code: str) -> dict[str, Any]:
    code = clean_code(code, "emissions code")
    row = store.one_or_raise(
        "SELECT e.*, p.code AS permit_code FROM emissions_readings e "
        "LEFT JOIN permits p ON p.id = e.permit_id WHERE e.code = ?",
        (code,),
        "emissions reading",
        code,
    )
    row["headroom_milli"] = int(row["limit_milli"]) - int(row["measured_milli"])
    row["of_limit_bp"] = int(row["measured_milli"]) * 10_000 // int(row["limit_milli"])
    return row


def schedule_inspection(
    store: Store,
    actor: str | None,
    code: str,
    equipment_kind: str,
    equipment_code: str,
    due_on: str,
) -> dict[str, Any]:
    """Schedule a PPE/equipment inspection by its due date."""
    code = clean_code(code, "inspection code")
    equipment_kind = specs.check_member(equipment_kind, specs.EQUIPMENT_KINDS, "equipment kind")
    equipment_code = clean_code(equipment_code, "equipment code")
    due = parse_date(due_on, "due on").isoformat()
    with store.audited(actor, "schedule", "equipment_inspection", code) as entry:
        entry.detail = f"{equipment_kind} {equipment_code} due={due}"
        store.insert_unique(
            "INSERT INTO equipment_inspections (code, equipment_kind, equipment_code, "
            "due_on, created_at) VALUES (?, ?, ?, ?, ?)",
            (code, equipment_kind, equipment_code, due, utc_now()),
            "equipment inspection",
            code,
        )
    return get_inspection(store, code)


def get_inspection(store: Store, code: str) -> dict[str, Any]:
    code = clean_code(code, "inspection code")
    return store.one_or_raise(
        "SELECT * FROM equipment_inspections WHERE code = ?",
        (code,),
        "equipment inspection",
        code,
    )


def complete_inspection(
    store: Store,
    actor: str | None,
    code: str,
    result: str,
    inspected_on: str | None = None,
    inspector: str = "",
    notes: str = "",
) -> dict[str, Any]:
    result = specs.check_member(result, specs.INSPECTION_RESULTS, "result")
    day = parse_date(inspected_on, "inspected on") if inspected_on else as_of_date(None)
    with store.audited(actor, "complete", "equipment_inspection", code) as entry:
        inspection = get_inspection(store, code)
        if inspection["result"] is not None:
            raise ConflictError(f"inspection {inspection['code']} is already completed")
        entry.code = inspection["code"]
        entry.detail = f"result={result}"
        store.conn.execute(
            "UPDATE equipment_inspections SET inspected_on = ?, result = ?, "
            "inspector = ?, notes = ? WHERE id = ?",
            (day.isoformat(), result, inspector.strip(), notes.strip(), inspection["id"]),
        )
    return get_inspection(store, code)


def list_inspections(
    store: Store, as_of: str | None = None, overdue_only: bool = False
) -> list[dict[str, Any]]:
    day = as_of_date(as_of)
    rows = store.rows("SELECT * FROM equipment_inspections ORDER BY due_on, code")
    for row in rows:
        row["overdue"] = row["result"] is None and parse_date(row["due_on"], "due on") < day
        row["days_overdue"] = (
            (day - parse_date(row["due_on"], "due on")).days if row["overdue"] else 0
        )
    return [r for r in rows if r["overdue"]] if overdue_only else rows


def safety_report(store: Store, as_of: str | None = None) -> dict[str, Any]:
    """Open incidents by severity, permits expired or expiring within 30
    days, over-limit emissions, and overdue inspections."""
    day = as_of_date(as_of)
    permits = list_permits(store, day.isoformat())
    incidents = store.rows(
        "SELECT severity, COUNT(*) AS n FROM incidents WHERE status != 'closed' "
        "GROUP BY severity ORDER BY severity"
    )
    emissions = store.aggregate(
        "SELECT COUNT(*) AS readings, "
        "SUM(CASE WHEN verdict = 'over_limit' THEN 1 ELSE 0 END) AS over_limit "
        "FROM emissions_readings"
    )
    overdue = list_inspections(store, day.isoformat(), overdue_only=True)
    failed = store.rows(
        "SELECT code, equipment_kind, equipment_code FROM equipment_inspections "
        "WHERE result = 'fail' ORDER BY code"
    )
    return {
        "as_of": day.isoformat(),
        "open_incidents_by_severity": incidents,
        "permits_expired": [p["code"] for p in permits if p["state"] == "expired"],
        "permits_expiring_soon": [p["code"] for p in permits if p["state"] == "expiring_soon"],
        "permits_suspended_or_revoked": [
            p["code"] for p in permits if p["state"] in ("suspended", "revoked")
        ],
        "emissions_readings": int(emissions["readings"]),
        "emissions_over_limit": int(emissions["over_limit"] or 0),
        "inspections_overdue": [i["code"] for i in overdue],
        "inspections_failed": failed,
    }

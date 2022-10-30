"""Safety and permits: incidents and near misses, the permit register,
emissions readings against limits, and PPE/equipment inspections.

The one hard block is domain-true: an expired or suspended permit linked
to a furnace blocks melting on that furnace. Everything else is tracked
and reported with expiry and overdue alerts, not invented interlocks."""

from typing import Any

from meltmark import specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store, utc_now
from meltmark.units import clean_code, clean_text, parse_date, parse_moment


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

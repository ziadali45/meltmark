"""Engineering change control: part revisions, change requests and
orders, and the impact assessment that gates implementation.

One revision of a part is active at a time. Activating a revision
supersedes the previous active one from the effectivity date, and a
superseded or obsolete revision blocks new orders that name it --
casting to a dead revision is the failure this module exists to stop.
Parts with no registered revisions are untouched, so the register can
be adopted part by part."""

from typing import Any

from meltmark import specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store, utc_now
from meltmark.units import as_of_date, clean_code, clean_text, parse_date


def _clean_revision(revision: str) -> str:
    return clean_text(revision, "revision").upper()


def register_revision(
    store: Store,
    actor: str | None,
    code: str,
    part_number: str,
    revision: str,
    description: str = "",
    serial_cut_in: str = "",
) -> dict[str, Any]:
    """Register a draft revision of a part. It orders nothing until a
    change activates it; the (part, revision) pair is unique."""
    code = clean_code(code, "revision code")
    part = clean_text(part_number, "part number")
    rev = _clean_revision(revision)
    with store.audited(actor, "register", "part_revision", code) as entry:
        entry.detail = f"{part} rev {rev}"
        store.insert_unique(
            "INSERT INTO part_revisions (code, part_number, revision, description, "
            "serial_cut_in, actor, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (code, part, rev, description.strip(), serial_cut_in.strip(), entry.actor, utc_now()),
            "part revision",
            code,
        )
    return get_revision(store, code)


def get_revision(store: Store, code: str) -> dict[str, Any]:
    return store.by_code(
        "SELECT * FROM part_revisions WHERE code = ?", code, "part revision", "revision code"
    )


def revision_of(store: Store, part_number: str, revision: str) -> dict[str, Any] | None:
    return store.one(
        "SELECT * FROM part_revisions WHERE part_number = ? AND revision = ?",
        (part_number.strip(), _clean_revision(revision)),
    )


def list_revisions(
    store: Store, part_number: str | None = None, status: str | None = None
) -> list[dict[str, Any]]:
    return store.filtered(
        "SELECT * FROM part_revisions",
        [
            ("part_number = ?", part_number.strip() if part_number else None),
            specs.member_filter("status = ?", status, specs.REVISION_STATUSES, "status"),
        ],
        "part_number, revision",
    )


def current_revision(
    store: Store, part_number: str, as_of: str | None = None
) -> dict[str, Any] | None:
    """The revision in force for a part on a date: the active one whose
    effectivity window covers the date, else None."""
    day = as_of_date(as_of).isoformat()
    return store.one(
        "SELECT * FROM part_revisions WHERE part_number = ? AND status = 'active' "
        "AND (effective_from IS NULL OR effective_from <= ?) "
        "AND (effective_to IS NULL OR effective_to > ?) ORDER BY revision DESC",
        (part_number.strip(), day, day),
    )


def activate_revision(
    store: Store,
    actor: str | None,
    code: str,
    effective_from: str | None = None,
    serial_cut_in: str = "",
) -> dict[str, Any]:
    """Make a draft revision the active one from its effectivity date,
    superseding the part's previous active revision in the same commit
    of work. The old revision keeps its history and gains an end date."""
    start = parse_date(effective_from, "effective from") if effective_from else as_of_date(None)
    with store.audited(actor, "activate", "part_revision", code) as entry:
        rev = get_revision(store, code)
        if rev["status"] != "draft":
            raise ConflictError(f"revision {rev['code']} is {rev['status']}, not draft")
        entry.code = rev["code"]
        entry.detail = f"{rev['part_number']} rev {rev['revision']} from {start.isoformat()}"
        previous = store.rows(
            "SELECT * FROM part_revisions WHERE part_number = ? AND status = 'active'",
            (rev["part_number"],),
        )
        for old in previous:
            store.conn.execute(
                "UPDATE part_revisions SET status = 'superseded', effective_to = ?, "
                "superseded_by = ? WHERE id = ?",
                (start.isoformat(), rev["revision"], old["id"]),
            )
        store.conn.execute(
            "UPDATE part_revisions SET status = 'active', effective_from = ?, "
            "serial_cut_in = CASE WHEN ? != '' THEN ? ELSE serial_cut_in END WHERE id = ?",
            (start.isoformat(), serial_cut_in.strip(), serial_cut_in.strip(), rev["id"]),
        )
    return get_revision(store, code)


def obsolete_revision(store: Store, actor: str | None, code: str) -> dict[str, Any]:
    """Withdraw a revision entirely: no new orders, no reactivation.
    An active revision must be superseded first so the part is never
    left silently without a current revision."""
    with store.audited(actor, "obsolete", "part_revision", code) as entry:
        rev = get_revision(store, code)
        if rev["status"] == "active":
            raise ConflictError(f"revision {rev['code']} is active; activate its successor first")
        if rev["status"] == "obsolete":
            raise ConflictError(f"revision {rev['code']} is already obsolete")
        entry.code = rev["code"]
        entry.detail = f"{rev['part_number']} rev {rev['revision']} withdrawn"
        store.conn.execute(
            "UPDATE part_revisions SET status = 'obsolete', "
            "effective_to = COALESCE(effective_to, ?) WHERE id = ?",
            (as_of_date(None).isoformat(), rev["id"]),
        )
    return get_revision(store, code)


def require_orderable_revision(store: Store, part_number: str, revision: str) -> None:
    """The order gate. Unregistered parts pass (register adopted part
    by part); a registered part may only be ordered at its active
    revision, never at a superseded, obsolete or still-draft one."""
    registered = store.rows(
        "SELECT revision, status FROM part_revisions WHERE part_number = ? ORDER BY revision",
        (part_number.strip(),),
    )
    if not registered:
        return
    wanted = _clean_revision(revision)
    match = next((r for r in registered if r["revision"] == wanted), None)
    if match is None:
        known = ", ".join(r["revision"] for r in registered)
        raise ConflictError(
            f"part {part_number.strip()} has no registered revision {wanted}; known: {known}"
        )
    if match["status"] != "active":
        raise ConflictError(
            f"part {part_number.strip()} revision {wanted} is {match['status']}; "
            "new orders need the active revision"
        )


def create_change(
    store: Store,
    actor: str | None,
    code: str,
    title: str,
    part_number: str,
    to_revision: str,
    reason: str,
    kind: str = "request",
    from_revision: str = "",
    requested_by: str = "",
) -> dict[str, Any]:
    """Open a change request (or a direct change order) moving a part
    to a new revision. The target revision must be registered draft
    or not yet registered; it may not already be active or dead."""
    code = clean_code(code, "change code")
    title = clean_text(title, "change title")
    part = clean_text(part_number, "part number")
    target = _clean_revision(to_revision)
    reason = clean_text(reason, "change reason")
    kind = specs.check_member(kind, specs.CHANGE_KINDS, "change kind")
    with store.audited(actor, "create", "engineering_change", code) as entry:
        existing = revision_of(store, part, target)
        if existing is not None and existing["status"] != "draft":
            raise ConflictError(
                f"part {part} revision {target} is {existing['status']}; "
                "a change targets a draft revision"
            )
        entry.detail = f"{kind} {part} -> rev {target}"
        store.insert_unique(
            "INSERT INTO engineering_changes (code, kind, title, part_number, "
            "from_revision, to_revision, reason, requested_by, actor, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                code,
                kind,
                title,
                part,
                _clean_revision(from_revision) if from_revision.strip() else "",
                target,
                reason,
                requested_by.strip() or entry.actor,
                entry.actor,
                utc_now(),
            ),
            "engineering change",
            code,
        )
    return get_change(store, code)


def get_change(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(
        "SELECT * FROM engineering_changes WHERE code = ?",
        code,
        "engineering change",
        "change code",
    )
    row["allowed_transitions"] = list(specs.CHANGE_TRANSITIONS[row["status"]])
    row["impacts"] = store.rows(
        "SELECT * FROM change_impacts WHERE change_id = ? ORDER BY area, code", (row["id"],)
    )
    return row


def list_changes(
    store: Store, status: str | None = None, part_number: str | None = None
) -> list[dict[str, Any]]:
    rows = store.filtered(
        "SELECT * FROM engineering_changes",
        [
            specs.member_filter("status = ?", status, specs.CHANGE_STATUSES, "status"),
            ("part_number = ?", part_number.strip() if part_number else None),
        ],
        "created_at, code",
    )
    for row in rows:
        row["allowed_transitions"] = list(specs.CHANGE_TRANSITIONS[row["status"]])
    return rows


def add_impact(
    store: Store,
    actor: str | None,
    code: str,
    change_code: str,
    area: str,
    detail: str,
    disposition: str = "none",
    owner: str = "",
) -> dict[str, Any]:
    """Record one assessed impact of a change: what it touches, how
    existing stock/orders are dispositioned, and who owns closing it.
    Impacts may be added until the change is decided."""
    code = clean_code(code, "impact code")
    area = specs.check_member(area, specs.IMPACT_AREAS, "impact area")
    disposition = specs.check_member(disposition, specs.IMPACT_DISPOSITIONS, "disposition")
    detail = clean_text(detail, "impact detail")
    with store.audited(actor, "add_impact", "engineering_change", change_code) as entry:
        change = get_change(store, change_code)
        if change["status"] in ("rejected", "implemented", "cancelled"):
            raise ConflictError(f"change {change['code']} is {change['status']}; impacts closed")
        entry.code = change["code"]
        entry.detail = f"{area}: {disposition}"
        store.insert_unique(
            "INSERT INTO change_impacts (code, change_id, area, detail, disposition, "
            "owner, actor, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (code, change["id"], area, detail, disposition, owner.strip(), entry.actor, utc_now()),
            "change impact",
            code,
        )
    return get_impact(store, code)


def get_impact(store: Store, code: str) -> dict[str, Any]:
    return store.by_code(
        "SELECT i.*, c.code AS change_code FROM change_impacts i "
        "JOIN engineering_changes c ON c.id = i.change_id WHERE i.code = ?",
        code,
        "change impact",
        "impact code",
    )


def complete_impact(
    store: Store, actor: str | None, code: str, completed_by: str = ""
) -> dict[str, Any]:
    with store.audited(actor, "complete_impact", "change_impact", code) as entry:
        impact = get_impact(store, code)
        if impact["status"] == "done":
            raise ConflictError(f"impact {impact['code']} is already done")
        entry.code = impact["code"]
        entry.detail = f"{impact['area']} disposition={impact['disposition']}"
        store.conn.execute(
            "UPDATE change_impacts SET status = 'done', completed_by = ?, "
            "completed_at = ? WHERE id = ?",
            (completed_by.strip() or entry.actor, utc_now(), impact["id"]),
        )
    return get_impact(store, code)


def transition_change(
    store: Store,
    actor: str | None,
    code: str,
    target: str,
    approved_by: str = "",
    decision_reason: str = "",
    effective_from: str | None = None,
    serial_cut_in: str = "",
) -> dict[str, Any]:
    """Move a change through its workflow. Approval and rejection are
    second-person decisions: the approver may not be the requester.
    Implementation is its own step (implement_change)."""
    target = specs.check_member(target, specs.CHANGE_STATUSES, "status")
    if target == "implemented":
        raise ConflictError("use implement_change so impacts and effectivity are checked")
    with store.audited(actor, "transition", "engineering_change", code) as entry:
        change = get_change(store, code)
        specs.check_transition(
            "change", change["code"], change["status"], target, specs.CHANGE_TRANSITIONS
        )
        decider = approved_by.strip()
        if target in ("approved", "rejected"):
            if not decider:
                raise ValidationError(f"{target} needs the deciding person named")
            if decider.lower() == change["requested_by"].lower():
                raise ConflictError("the requester cannot decide their own change")
        start = parse_date(effective_from, "effective from") if effective_from else None
        entry.code = change["code"]
        entry.detail = f"{change['status']} -> {target}"
        store.conn.execute(
            "UPDATE engineering_changes SET status = ?, "
            "approved_by = CASE WHEN ? != '' THEN ? ELSE approved_by END, "
            "decision_reason = CASE WHEN ? != '' THEN ? ELSE decision_reason END, "
            "effective_from = COALESCE(?, effective_from), "
            "serial_cut_in = CASE WHEN ? != '' THEN ? ELSE serial_cut_in END, "
            "decided_at = CASE WHEN ? IN ('approved', 'rejected') THEN ? ELSE decided_at END "
            "WHERE id = ?",
            (
                target,
                decider,
                decider,
                decision_reason.strip(),
                decision_reason.strip(),
                start.isoformat() if start else None,
                serial_cut_in.strip(),
                serial_cut_in.strip(),
                target,
                utc_now(),
                change["id"],
            ),
        )
    return get_change(store, code)


def implement_change(
    store: Store,
    actor: str | None,
    code: str,
    effectivity: str | None = None,
    serial_cut_in: str = "",
) -> dict[str, Any]:
    """Implement an approved change: every impact closed, the target
    revision registered if needed and activated from the effectivity
    date, the previous revision superseded. All in one transaction,
    so the register never shows a half-applied change."""
    with store.audited(actor, "implement", "engineering_change", code) as entry:
        change = get_change(store, code)
        specs.check_transition(
            "change", change["code"], change["status"], "implemented", specs.CHANGE_TRANSITIONS
        )
        open_impacts = [i["code"] for i in change["impacts"] if i["status"] != "done"]
        if open_impacts:
            raise ConflictError(
                f"change {change['code']} has open impacts: {', '.join(open_impacts)}"
            )
        start = (
            parse_date(effectivity, "effective from")
            if effectivity
            else parse_date(change["effective_from"], "effective from")
            if change["effective_from"]
            else as_of_date(None)
        )
        cut_in = serial_cut_in.strip() or change["serial_cut_in"]
        target = revision_of(store, change["part_number"], change["to_revision"])
        if target is None:
            target = register_revision(
                store,
                actor,
                f"REV-{change['part_number']}-{change['to_revision']}",
                change["part_number"],
                change["to_revision"],
                change["title"],
                cut_in,
            )
        activate_revision(store, actor, target["code"], start.isoformat(), cut_in)
        entry.code = change["code"]
        entry.detail = (
            f"{change['part_number']} rev {change['to_revision']} from {start.isoformat()}"
        )
        store.conn.execute(
            "UPDATE engineering_changes SET status = 'implemented', effective_from = ?, "
            "serial_cut_in = ?, implemented_at = ? WHERE id = ?",
            (start.isoformat(), cut_in, utc_now(), change["id"]),
        )
    return get_change(store, code)


def impact_report(store: Store, code: str) -> dict[str, Any]:
    """One change's impact picture: counts by area and disposition,
    what is still open and who owns it."""
    change = get_change(store, code)
    by_area: dict[str, int] = {}
    by_disposition: dict[str, int] = {}
    for impact in change["impacts"]:
        by_area[impact["area"]] = by_area.get(impact["area"], 0) + 1
        by_disposition[impact["disposition"]] = by_disposition.get(impact["disposition"], 0) + 1
    open_rows = [i for i in change["impacts"] if i["status"] == "open"]
    return {
        "change_code": change["code"],
        "part_number": change["part_number"],
        "from_revision": change["from_revision"],
        "to_revision": change["to_revision"],
        "status": change["status"],
        "impacts_total": len(change["impacts"]),
        "impacts_open": len(open_rows),
        "by_area": by_area,
        "by_disposition": by_disposition,
        "open": [
            {"code": i["code"], "area": i["area"], "owner": i["owner"], "detail": i["detail"]}
            for i in open_rows
        ],
        "ready_to_implement": change["status"] == "approved" and not open_rows,
    }


def engineering_report(store: Store, as_of: str | None = None) -> dict[str, Any]:
    """Open changes by status with ageing, revisions by status, and
    the exposure that matters: open orders still naming a revision
    that is no longer active for their part."""
    day = as_of_date(as_of)
    by_status = store.rows(
        "SELECT status, COUNT(*) AS n FROM engineering_changes GROUP BY status ORDER BY status"
    )
    revisions = store.rows(
        "SELECT status, COUNT(*) AS n FROM part_revisions GROUP BY status ORDER BY status"
    )
    stale_orders = store.rows(
        "SELECT o.code AS order_code, o.part_number, o.revision, r.status AS revision_status, "
        "o.status AS order_status FROM orders o "
        "JOIN part_revisions r ON r.part_number = o.part_number AND r.revision = o.revision "
        "WHERE r.status != 'active' AND o.status IN ('draft', 'confirmed', 'in_production') "
        "ORDER BY o.code"
    )
    open_changes = []
    for change in list_changes(store):
        if change["status"] in ("draft", "submitted", "approved"):
            created = parse_date(change["created_at"][:10], "created at")
            open_changes.append(
                {
                    "code": change["code"],
                    "part_number": change["part_number"],
                    "to_revision": change["to_revision"],
                    "status": change["status"],
                    "age_days": (day - created).days,
                    "open_impacts": store.aggregate(
                        "SELECT COUNT(*) AS n FROM change_impacts "
                        "WHERE change_id = ? AND status = 'open'",
                        (change["id"],),
                    )["n"],
                }
            )
    return {
        "as_of": day.isoformat(),
        "changes_by_status": {r["status"]: int(r["n"]) for r in by_status},
        "revisions_by_status": {r["status"]: int(r["n"]) for r in revisions},
        "open_changes": open_changes,
        "stale_revision_orders": stale_orders,
    }

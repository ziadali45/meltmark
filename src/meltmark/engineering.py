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
from meltmark.errors import ConflictError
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

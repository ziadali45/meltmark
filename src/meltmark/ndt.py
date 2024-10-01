"""Non-destructive testing examinations: radiography, ultrasonic,
magnetic-particle, dye-penetrant, visual and eddy-current checks on
castings, with indications recorded while the examination is open.

Completion derives the result from indication dispositions: any
reject indication rejects the examination, a repair disposition
accepts it only with repair, and anything else accepts. The result
is never typed in, so a completed examination cannot claim accept
over a recorded reject indication."""

from typing import Any

from meltmark import specs
from meltmark.errors import ConflictError, NotFoundError, ValidationError
from meltmark.store import Rows, Store, utc_now
from meltmark.units import clean_code, clean_text, date_or_today, require_non_negative

_SELECT = (
    "SELECT e.*, l.code AS lot_code FROM ndt_examinations e LEFT JOIN lots l ON l.id = e.lot_id"
)


def create_examination(
    store: Store,
    actor: str | None,
    code: str,
    part_number: str,
    method: str,
    quantity: int,
    lot_code: str | None = None,
    standard: str = "",
    inspector: str = "",
    examined_on: str | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """Open an examination of a quantity of one part by one method."""
    cleaned = clean_code(code, "examination code")
    part = clean_text(part_number, "part number")
    chosen = specs.check_member(method, specs.NDT_METHODS, "ndt method")
    if quantity < 1:
        raise ValidationError(f"quantity must be at least 1, got {quantity}")
    day = date_or_today(examined_on, "examined on")
    with store.audited(actor, "create", "ndt_examination", cleaned) as entry:
        lot_id = None
        if lot_code:
            lot = store.one("SELECT id FROM lots WHERE code = ?", (lot_code.strip(),))
            if lot is None:
                raise NotFoundError(f"lot not found: {lot_code}")
            lot_id = int(lot["id"])
        entry.detail = f"part={part} method={chosen} quantity={quantity}"
        store.insert_unique(
            "INSERT INTO ndt_examinations (code, lot_id, part_number, method, "
            "standard, inspector, examined_on, quantity, notes, actor, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                cleaned,
                lot_id,
                part,
                chosen,
                standard.strip(),
                inspector.strip(),
                day,
                quantity,
                notes.strip(),
                entry.actor,
                utc_now(),
            ),
            "ndt examination",
            cleaned,
        )
    return get_examination(store, cleaned)


def _decorate(store: Store, rows: Rows) -> Rows:
    store.attach_children(rows, "ndt_indications", "examination_id", "indications", "code")
    for row in rows:
        row["indication_count"] = len(row["indications"])
        row["reject_count"] = sum(
            1 for item in row["indications"] if item["disposition"] == "reject"
        )
    return rows


def get_examination(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(_SELECT + " WHERE e.code = ?", code, "ndt examination", "examination code")
    return _decorate(store, [row])[0]


def list_examinations(
    store: Store,
    part_number: str | None = None,
    method: str | None = None,
    status: str | None = None,
) -> Rows:
    rows = store.filtered(
        _SELECT,
        [
            ("e.part_number = ?", part_number.strip() if part_number else None),
            specs.member_filter("e.method = ?", method, specs.NDT_METHODS, "ndt method"),
            specs.member_filter("e.status = ?", status, specs.NDT_STATUSES, "status"),
        ],
        "e.examined_on DESC, e.code",
    )
    return _decorate(store, rows)


def add_indication(
    store: Store,
    actor: str | None,
    code: str,
    examination_code: str,
    kind: str,
    disposition: str,
    size_milli_mm: int = 0,
    location: str = "",
) -> dict[str, Any]:
    """Record one indication; only an open examination accepts them."""
    cleaned = clean_code(code, "indication code")
    chosen_kind = specs.check_member(kind, specs.INDICATION_KINDS, "indication kind")
    chosen_disposition = specs.check_member(
        disposition, specs.INDICATION_DISPOSITIONS, "indication disposition"
    )
    require_non_negative(size_milli_mm, "indication size")
    with store.audited(actor, "add_indication", "ndt_examination", examination_code) as entry:
        examination = get_examination(store, examination_code)
        entry.code = examination["code"]
        if examination["status"] != "open":
            raise ConflictError(
                f"examination {examination['code']} is {examination['status']}; "
                "indications are recorded while it is open"
            )
        entry.detail = f"kind={chosen_kind} disposition={chosen_disposition}"
        store.insert_unique(
            "INSERT INTO ndt_indications (code, examination_id, kind, size_milli_mm, "
            "location, disposition, actor, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                cleaned,
                examination["id"],
                chosen_kind,
                size_milli_mm,
                location.strip(),
                chosen_disposition,
                entry.actor,
                utc_now(),
            ),
            "ndt indication",
            cleaned,
        )
    return get_examination(store, examination_code)

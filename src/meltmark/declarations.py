"""Material declarations: substances declared against a part weight
for customer substance reporting.

Declared, declarable and prohibited shares derive from substance
masses in basis points of the part weight. Submission refuses a
declaration with no substances, substance mass beyond the part
weight, or any prohibited substance; the customer decision then
accepts or rejects with a recorded reason."""

from typing import Any

from meltmark import specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Rows, Store, utc_now
from meltmark.units import clean_code, clean_text, date_or_today, require_positive


def create_declaration(
    store: Store,
    actor: str | None,
    code: str,
    part_number: str,
    part_weight_g: int,
    customer_code: str = "",
    notes: str = "",
) -> dict[str, Any]:
    """Draft a material declaration for one part."""
    cleaned = clean_code(code, "declaration code")
    part = clean_text(part_number, "part number")
    require_positive(part_weight_g, "part weight")
    with store.audited(actor, "create", "material_declaration", cleaned) as entry:
        entry.detail = f"part={part} weight_g={part_weight_g}"
        store.insert_unique(
            "INSERT INTO material_declarations (code, part_number, customer_code, "
            "part_weight_g, notes, actor, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                cleaned,
                part,
                customer_code.strip(),
                part_weight_g,
                notes.strip(),
                entry.actor,
                utc_now(),
            ),
            "material declaration",
            cleaned,
        )
    return get_declaration(store, cleaned)


def _decorate(store: Store, rows: Rows) -> Rows:
    store.attach_children(
        rows, "declared_substances", "declaration_id", "substances", "category, code"
    )
    for row in rows:
        weight = int(row["part_weight_g"])
        substances = row["substances"]
        declared_g = sum(int(s["mass_g"]) for s in substances)
        prohibited_g = sum(int(s["mass_g"]) for s in substances if s["category"] == "prohibited")
        row["declared_g"] = declared_g
        row["declared_bp"] = declared_g * 10_000 // weight
        row["prohibited_g"] = prohibited_g
        row["prohibited_bp"] = prohibited_g * 10_000 // weight
        row["substance_count"] = len(substances)
    return rows


def get_declaration(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(
        "SELECT * FROM material_declarations WHERE code = ?",
        code,
        "material declaration",
        "declaration code",
    )
    return _decorate(store, [row])[0]


def list_declarations(
    store: Store, part_number: str | None = None, status: str | None = None
) -> Rows:
    rows = store.filtered(
        "SELECT * FROM material_declarations",
        [
            ("part_number = ?", part_number.strip() if part_number else None),
            specs.member_filter("status = ?", status, specs.DECLARATION_STATUSES, "status"),
        ],
        "part_number, code",
    )
    return _decorate(store, rows)


def add_substance(
    store: Store,
    actor: str | None,
    code: str,
    declaration_code: str,
    name: str,
    category: str,
    mass_g: int,
    cas_number: str = "",
) -> dict[str, Any]:
    """Declare one substance on a draft declaration."""
    cleaned = clean_code(code, "substance code")
    substance = clean_text(name, "substance name")
    chosen = specs.check_member(category, specs.SUBSTANCE_CATEGORIES, "category")
    require_positive(mass_g, "substance mass")
    with store.audited(actor, "add_substance", "material_declaration", declaration_code) as e:
        declaration = get_declaration(store, declaration_code)
        e.code = declaration["code"]
        if declaration["status"] != "draft":
            raise ConflictError(
                f"declaration {declaration['code']} is {declaration['status']}; "
                "substances change while it is a draft"
            )
        e.detail = f"name={substance} category={chosen} mass_g={mass_g}"
        store.insert_unique(
            "INSERT INTO declared_substances (code, declaration_id, name, cas_number, "
            "category, mass_g, actor, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                cleaned,
                declaration["id"],
                substance,
                cas_number.strip(),
                chosen,
                mass_g,
                e.actor,
                utc_now(),
            ),
            "declared substance",
            cleaned,
        )
    return get_declaration(store, declaration_code)


def submit_declaration(
    store: Store, actor: str | None, code: str, submitted_on: str | None = None
) -> dict[str, Any]:
    """Submit a draft whose substances fit the part weight with no
    prohibited substance declared."""
    day = date_or_today(submitted_on, "submitted on")
    with store.audited(actor, "submit", "material_declaration", code) as entry:
        declaration = get_declaration(store, code)
        entry.code = declaration["code"]
        if declaration["status"] != "draft":
            raise ConflictError(
                f"declaration {declaration['code']} is {declaration['status']}; "
                "only a draft submits"
            )
        if not declaration["substances"]:
            raise ConflictError(f"declaration {declaration['code']} declares no substances")
        if int(declaration["declared_g"]) > int(declaration["part_weight_g"]):
            raise ValidationError(
                f"declared {declaration['declared_g']} g exceeds part weight "
                f"{declaration['part_weight_g']} g"
            )
        if int(declaration["prohibited_g"]) > 0:
            raise ValidationError(
                f"declaration {declaration['code']} contains "
                f"{declaration['prohibited_g']} g of prohibited substances"
            )
        entry.detail = f"declared_bp={declaration['declared_bp']}"
        store.conn.execute(
            "UPDATE material_declarations SET status = 'submitted', submitted_on = ? WHERE id = ?",
            (day, declaration["id"]),
        )
    return get_declaration(store, code)


def decide_declaration(
    store: Store,
    actor: str | None,
    code: str,
    decision: str,
    reason: str = "",
    decided_on: str | None = None,
) -> dict[str, Any]:
    """Record the customer decision on a submitted declaration."""
    if decision not in ("accepted", "rejected"):
        raise ValidationError(f"decision must be accepted or rejected, got {decision!r}")
    if decision == "rejected" and not reason.strip():
        raise ValidationError("a rejected declaration needs a decision reason")
    day = date_or_today(decided_on, "decided on")
    with store.audited(actor, "decide", "material_declaration", code) as entry:
        declaration = get_declaration(store, code)
        entry.code = declaration["code"]
        if declaration["status"] != "submitted":
            raise ConflictError(
                f"declaration {declaration['code']} is {declaration['status']}; "
                "only a submitted declaration is decided"
            )
        if declaration["submitted_on"] and day < str(declaration["submitted_on"]):
            raise ValidationError(
                f"decided on {day} is before submitted on {declaration['submitted_on']}"
            )
        entry.detail = f"decision={decision}"
        store.conn.execute(
            "UPDATE material_declarations SET status = ?, decided_on = ?, "
            "decision_reason = ? WHERE id = ?",
            (decision, day, reason.strip(), declaration["id"]),
        )
    return get_declaration(store, code)


def declarations_report(store: Store) -> dict[str, Any]:
    """Declarations by status and prohibited mass still in drafts."""
    totals = store.aggregate(
        "SELECT COUNT(*) AS declarations, SUM(status = 'accepted') AS accepted, "
        "SUM(status = 'rejected') AS rejected, SUM(status = 'submitted') AS submitted "
        "FROM material_declarations"
    )
    prohibited = store.aggregate(
        "SELECT COALESCE(SUM(s.mass_g), 0) AS prohibited_g "
        "FROM declared_substances s "
        "JOIN material_declarations d ON d.id = s.declaration_id "
        "WHERE s.category = 'prohibited' AND d.status = 'draft'"
    )
    decided = int(totals["accepted"] or 0) + int(totals["rejected"] or 0)
    return {
        "declarations": int(totals["declarations"]),
        "submitted": int(totals["submitted"] or 0),
        "accepted": int(totals["accepted"] or 0),
        "rejected": int(totals["rejected"] or 0),
        "acceptance_bp": (int(totals["accepted"] or 0) * 10_000 // decided if decided else 0),
        "draft_prohibited_g": int(prohibited["prohibited_g"]),
    }

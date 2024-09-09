"""First-article inspection: full dimensional layout of the first
casting off a new or changed pattern.

Dimensions are declared with nominal and tolerance in micrometres,
then measured; the verdict is computed, never typed. Disposition
requires every declared dimension measured, and acceptance is
refused while any dimension fails — conditional acceptance names
the deviation in notes.
"""

from typing import Any

from meltmark import specs, tooling
from meltmark.errors import ConflictError
from meltmark.store import Store, utc_now
from meltmark.units import clean_code, clean_text, require_positive


def create_fai(
    store: Store,
    actor: str | None,
    code: str,
    part_number: str,
    reason: str,
    tooling_code: str | None = None,
    notes: str = "",
) -> dict[str, Any]:
    code = clean_code(code, "fai code")
    reason = specs.check_member(reason, specs.FAI_REASONS, "reason")
    with store.audited(actor, "create", "first_article_inspection", code) as entry:
        tool = tooling.get_tooling(store, tooling_code) if tooling_code else None
        entry.detail = f"{part_number.strip()} {reason}"
        store.insert_unique(
            "INSERT INTO first_article_inspections (code, part_number, tooling_id, "
            "reason, notes, actor, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                code,
                clean_text(part_number, "part number"),
                tool["id"] if tool else None,
                reason,
                notes.strip(),
                entry.actor,
                utc_now(),
            ),
            "first-article inspection",
            code,
        )
    return get_fai(store, code)


def _dimension_row(row: dict[str, Any]) -> dict[str, Any]:
    measured = row["measured_um"]
    if measured is None:
        row["verdict"] = "pending"
        row["deviation_um"] = None
    else:
        deviation = int(measured) - int(row["nominal_um"])
        row["deviation_um"] = deviation
        row["verdict"] = "pass" if abs(deviation) <= int(row["tolerance_um"]) else "fail"
    return row


def get_fai(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(
        "SELECT f.*, t.code AS tooling_code FROM first_article_inspections f "
        "LEFT JOIN tooling t ON t.id = f.tooling_id WHERE f.code = ?",
        code,
        "first-article inspection",
        "fai code",
    )
    dimensions = store.rows(
        "SELECT d.*, c.code AS characteristic_code FROM fai_dimensions d "
        "LEFT JOIN special_characteristics c ON c.id = d.characteristic_id "
        "WHERE d.fai_id = ? ORDER BY d.code",
        (row["id"],),
    )
    row["dimensions"] = [_dimension_row(dimension) for dimension in dimensions]
    row["pending_count"] = sum(1 for d in row["dimensions"] if d["verdict"] == "pending")
    row["failed_count"] = sum(1 for d in row["dimensions"] if d["verdict"] == "fail")
    return row


def add_dimension(
    store: Store,
    actor: str | None,
    code: str,
    fai_code: str,
    name: str,
    nominal_um: int,
    tolerance_um: int,
    characteristic_code: str | None = None,
) -> dict[str, Any]:
    code = clean_code(code, "dimension code")
    require_positive(tolerance_um, "tolerance")
    with store.audited(actor, "add_dimension", "first_article_inspection", fai_code) as entry:
        fai = get_fai(store, fai_code)
        entry.code = fai["code"]
        entry.detail = name.strip()
        if fai["disposition"] != "open":
            raise ConflictError(f"fai {fai['code']} is {fai['disposition']}")
        characteristic_id = None
        if characteristic_code:
            characteristic = store.by_code(
                "SELECT id FROM special_characteristics WHERE code = ?",
                characteristic_code,
                "special characteristic",
                "characteristic code",
            )
            characteristic_id = characteristic["id"]
        store.insert_unique(
            "INSERT INTO fai_dimensions (code, fai_id, characteristic_id, name, "
            "nominal_um, tolerance_um, actor, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                code,
                fai["id"],
                characteristic_id,
                clean_text(name, "name"),
                nominal_um,
                tolerance_um,
                entry.actor,
                utc_now(),
            ),
            "fai dimension",
            code,
        )
    return get_fai(store, fai_code)


def measure_dimension(
    store: Store, actor: str | None, dimension_code: str, measured_um: int
) -> dict[str, Any]:
    with store.audited(actor, "measure", "fai_dimension", dimension_code) as entry:
        dimension = store.by_code(
            "SELECT d.*, f.code AS fai_code, f.disposition FROM fai_dimensions d "
            "JOIN first_article_inspections f ON f.id = d.fai_id WHERE d.code = ?",
            dimension_code,
            "fai dimension",
            "dimension code",
        )
        entry.code = dimension["code"]
        entry.detail = f"measured_um={measured_um}"
        if dimension["disposition"] != "open":
            raise ConflictError(f"fai {dimension['fai_code']} is {dimension['disposition']}")
        store.conn.execute(
            "UPDATE fai_dimensions SET measured_um = ? WHERE id = ?",
            (measured_um, dimension["id"]),
        )
    return get_fai(store, str(dimension["fai_code"]))

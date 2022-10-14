"""Alloys and their chemistry specifications."""

from typing import Any

from meltmark import specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store, utc_now
from meltmark.units import clean_code, clean_text, like_pattern


def create_alloy(
    store: Store,
    actor: str | None,
    code: str,
    name: str,
    family: str,
    melt_temp_c: int | None = None,
    pour_temp_c: int | None = None,
) -> dict[str, Any]:
    code = clean_code(code, "alloy code")
    name = clean_text(name, "alloy name")
    family = specs.check_member(family, specs.ALLOY_FAMILIES, "family")
    for label, temp in (("melt_temp_c", melt_temp_c), ("pour_temp_c", pour_temp_c)):
        if temp is not None and not (0 < temp <= 3000):
            raise ValidationError(f"{label} must be between 1 and 3000 C, got {temp}")
    if melt_temp_c is not None and pour_temp_c is not None and pour_temp_c < melt_temp_c:
        raise ValidationError("pour temperature must not be below melt temperature")
    with store.audited(actor, "create", "alloy", code) as entry:
        entry.detail = f"family={family}"
        alloy_id = store.insert_unique(
            "INSERT INTO alloys (code, name, family, melt_temp_c, pour_temp_c, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (code, name, family, melt_temp_c, pour_temp_c, utc_now()),
            "alloy",
            code,
        )
    return get_alloy(store, code) | {"id": alloy_id}


def get_alloy(store: Store, code: str) -> dict[str, Any]:
    code = clean_code(code, "alloy code")
    row = store.one_or_raise("SELECT * FROM alloys WHERE code = ?", (code,), "alloy", code)
    row["chemistry"] = store.rows(
        "SELECT element, min_bp, max_bp, target_bp FROM chemistry "
        "WHERE alloy_id = ? ORDER BY element",
        (row["id"],),
    )
    return row


def require_alloy(store: Store, code: str, *, active: bool = False) -> dict[str, Any]:
    row = get_alloy(store, code)
    if active and row["status"] != "active":
        raise ConflictError(f"alloy {row['code']} is {row['status']}, not active")
    return row


def list_alloys(
    store: Store, search: str | None = None, family: str | None = None
) -> list[dict[str, Any]]:
    fam = specs.check_member(family, specs.ALLOY_FAMILIES, "family") if family else None
    return store.rows(
        "SELECT a.*, COUNT(c.element) AS elements FROM alloys a "
        "LEFT JOIN chemistry c ON c.alloy_id = a.id "
        "WHERE (? IS NULL OR a.family = ?) "
        "AND (? IS NULL OR a.code LIKE ? ESCAPE '\\' OR a.name LIKE ? ESCAPE '\\') "
        "GROUP BY a.id ORDER BY a.code",
        (fam, fam, search, like_pattern(search or ""), like_pattern(search or "")),
    )


def set_status(store: Store, actor: str | None, code: str, status: str) -> dict[str, Any]:
    status = specs.check_member(status, specs.ALLOY_STATUSES, "status")
    with store.audited(actor, "set_status", "alloy", code) as entry:
        alloy = get_alloy(store, code)
        if alloy["status"] == status:
            raise ConflictError(f"alloy {alloy['code']} is already {status}")
        store.conn.execute("UPDATE alloys SET status = ? WHERE id = ?", (status, alloy["id"]))
        entry.code, entry.detail = alloy["code"], f"status={status}"
    return get_alloy(store, code)


def set_hardness_spec(
    store: Store, actor: str | None, code: str, min_hb: int, max_hb: int
) -> dict[str, Any]:
    """Set the Brinell hardness specification heat treatment and inspection
    judge results against."""
    if not (0 < min_hb <= max_hb <= 1000):
        raise ValidationError(
            f"hardness spec must satisfy 0 < min <= max <= 1000 HB, got {min_hb}..{max_hb}"
        )
    with store.audited(actor, "set_hardness_spec", "alloy", code) as entry:
        alloy = get_alloy(store, code)
        store.conn.execute(
            "UPDATE alloys SET hardness_min_hb = ?, hardness_max_hb = ? WHERE id = ?",
            (min_hb, max_hb, alloy["id"]),
        )
        entry.code, entry.detail = alloy["code"], f"{min_hb}..{max_hb} HB"
    return get_alloy(store, code)


def hardness_verdict(alloy: dict[str, Any], hardness_hb: int) -> str:
    """Judge a hardness result: in_spec, below_min, above_max, or no_spec
    when the alloy declares no hardness specification."""
    if alloy.get("hardness_min_hb") is None:
        return "no_spec"
    if hardness_hb < alloy["hardness_min_hb"]:
        return "below_min"
    if hardness_hb > alloy["hardness_max_hb"]:
        return "above_max"
    return "in_spec"


def set_chemistry(
    store: Store,
    actor: str | None,
    code: str,
    element: str,
    min_bp: int,
    max_bp: int,
    target_bp: int | None = None,
) -> dict[str, Any]:
    """Set one element range. The whole specification is re-validated inside the
    transaction: ranges ordered, target inside its range, and the sum of all
    minimums cannot exceed 100% (an impossible melt)."""
    element = specs.check_element(element)
    if not (0 <= min_bp <= max_bp <= 10_000):
        raise ValidationError(
            f"chemistry range must satisfy 0 <= min <= max <= 100%, got {min_bp}..{max_bp} bp"
        )
    if target_bp is not None and not (min_bp <= target_bp <= max_bp):
        raise ValidationError(f"target {target_bp} bp is outside {min_bp}..{max_bp} bp")
    with store.audited(actor, "set_chemistry", "alloy", code) as entry:
        alloy = get_alloy(store, code)
        others = store.aggregate(
            "SELECT COALESCE(SUM(min_bp), 0) AS s FROM chemistry "
            "WHERE alloy_id = ? AND element != ?",
            (alloy["id"], element),
        )
        if others["s"] + min_bp > 10_000:
            raise ValidationError(
                f"element minimums would sum to {others['s'] + min_bp} bp, over 100%"
            )
        store.conn.execute(
            "INSERT INTO chemistry (alloy_id, element, min_bp, max_bp, target_bp) "
            "VALUES (?, ?, ?, ?, ?) ON CONFLICT(alloy_id, element) DO UPDATE SET "
            "min_bp = excluded.min_bp, max_bp = excluded.max_bp, target_bp = excluded.target_bp",
            (alloy["id"], element, min_bp, max_bp, target_bp),
        )
        entry.code, entry.detail = alloy["code"], f"{element} {min_bp}..{max_bp}"
    return get_alloy(store, code)


def check_chemistry(store: Store, code: str, measured_bp: dict[str, int]) -> dict[str, Any]:
    """Judge a measured composition against the specification. Every specified
    element must be measured; unmeasured or out-of-range elements fail loudly
    in the result rather than passing by omission."""
    alloy = get_alloy(store, code)
    measured = {specs.check_element(k): v for k, v in measured_bp.items()}
    for element, value in measured.items():
        if not (0 <= value <= 10_000):
            raise ValidationError(f"measured {element} must be 0..100%, got {value} bp")
    results: list[dict[str, Any]] = []
    for spec in alloy["chemistry"]:
        element = spec["element"]
        reading = measured.get(element)
        if reading is None:
            verdict = "missing"
        elif reading < spec["min_bp"]:
            verdict = "below_min"
        elif reading > spec["max_bp"]:
            verdict = "above_max"
        else:
            verdict = "in_range"
        results.append({**spec, "measured_bp": reading, "verdict": verdict})
    specified = {r["element"] for r in results}
    extra = sorted(set(measured) - specified)
    passed = all(r["verdict"] == "in_range" for r in results) and bool(results)
    return {
        "alloy": alloy["code"],
        "passed": passed,
        "results": results,
        "unspecified_measured": extra,
    }

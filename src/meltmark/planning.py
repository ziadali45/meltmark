"""Production planning for charge materials and cores. A charge
profile states, per part, the charge grams behind one good casting,
the melt yield and cores per casting, split across material kinds by
share. An MRP run explodes confirmed and in-production orders due
inside its horizon: required charge by material kind against
material-lot stock, required cores against core stock, shortages in
exact grams and units with a suggested order quantity. Orders whose
part has no profile are reported as unplanned, never silently
assumed."""

from typing import Any

from meltmark import specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store
from meltmark.units import clean_code, clean_text, require_non_negative, require_positive


def set_profile(
    store: Store,
    actor: str | None,
    code: str,
    part_number: str,
    charge_g_per_casting: int,
    yield_bp: int = 10_000,
    cores_per_casting: int = 0,
) -> dict[str, Any]:
    part = clean_text(part_number, "part number")
    require_positive(charge_g_per_casting, "charge per casting")
    if not 1 <= yield_bp <= 10_000:
        raise ValidationError(f"yield must be 1..10000 bp, got {yield_bp}")
    require_non_negative(cores_per_casting, "cores per casting")
    cleaned = clean_code(code, "profile code")
    with store.audited(actor, "set_profile", "charge_profile", cleaned) as entry:
        entry.detail = f"part={part} charge_g={charge_g_per_casting} yield_bp={yield_bp}"
        existing = store.one("SELECT id FROM charge_profiles WHERE part_number = ?", (part,))
        if existing is not None:
            store.conn.execute(
                "UPDATE charge_profiles SET code = ?, charge_g_per_casting = ?, "
                "yield_bp = ?, cores_per_casting = ? WHERE id = ?",
                (cleaned, charge_g_per_casting, yield_bp, cores_per_casting, existing["id"]),
            )
        else:
            store.insert_audited_row(
                entry,
                "charge_profiles",
                {
                    "code": cleaned,
                    "part_number": part,
                    "charge_g_per_casting": charge_g_per_casting,
                    "yield_bp": yield_bp,
                    "cores_per_casting": cores_per_casting,
                },
                "charge profile",
                cleaned,
            )
    return get_profile(store, part)


def get_profile(store: Store, part_number: str) -> dict[str, Any]:
    part = clean_text(part_number, "part number")
    row = store.one("SELECT * FROM charge_profiles WHERE part_number = ?", (part,))
    if row is None:
        raise ConflictError(f"no charge profile for part {part}")
    row["lines"] = store.rows(
        "SELECT * FROM charge_profile_lines WHERE profile_id = ? ORDER BY material_kind",
        (row["id"],),
    )
    row["share_total_bp"] = sum(int(line["share_bp"]) for line in row["lines"])
    return row


def list_profiles(store: Store) -> list[dict[str, Any]]:
    return [
        get_profile(store, row["part_number"])
        for row in store.rows("SELECT part_number FROM charge_profiles ORDER BY part_number")
    ]


def set_profile_line(
    store: Store,
    actor: str | None,
    code: str,
    part_number: str,
    material_kind: str,
    share_bp: int,
) -> dict[str, Any]:
    kind = specs.check_member(material_kind, specs.MATERIAL_KINDS, "material kind")
    if not 1 <= share_bp <= 10_000:
        raise ValidationError(f"share must be 1..10000 bp, got {share_bp}")
    cleaned = clean_code(code, "profile line code")
    with store.audited(actor, "set_profile_line", "charge_profile_line", cleaned) as entry:
        profile = get_profile(store, part_number)
        entry.detail = f"part={profile['part_number']} kind={kind} share_bp={share_bp}"
        others = sum(
            int(line["share_bp"]) for line in profile["lines"] if line["material_kind"] != kind
        )
        if others + share_bp > 10_000:
            raise ConflictError(
                f"profile shares for {profile['part_number']} would total "
                f"{others + share_bp} bp, over 10000"
            )
        existing = store.one(
            "SELECT id FROM charge_profile_lines WHERE profile_id = ? AND material_kind = ?",
            (profile["id"], kind),
        )
        if existing is not None:
            store.conn.execute(
                "UPDATE charge_profile_lines SET code = ?, share_bp = ? WHERE id = ?",
                (cleaned, share_bp, existing["id"]),
            )
        else:
            store.insert_audited_row(
                entry,
                "charge_profile_lines",
                {
                    "code": cleaned,
                    "profile_id": profile["id"],
                    "material_kind": kind,
                    "share_bp": share_bp,
                },
                "charge profile line",
                cleaned,
            )
    return get_profile(store, part_number)

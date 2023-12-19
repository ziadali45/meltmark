"""Carbon accounting over recorded energy. Emission factors are dated
per source; a period report prices each entry at the factor in force
on its recorded date, names sources with no factor instead of
guessing, and divides by the good tonnes poured in the period."""

from typing import Any

from meltmark import specs
from meltmark.errors import ValidationError
from meltmark.store import Rows, Store
from meltmark.units import clean_code, clean_period, parse_date, require_non_negative


def set_factor(
    store: Store,
    actor: str | None,
    code: str,
    asset_kind: str,
    source_kind: str,
    factor_g_per_kwh: int,
    effective_from: str,
    *,
    note: str = "",
) -> dict[str, Any]:
    """Declare an emission factor from a date. A later factor for the
    same source supersedes by date, never by editing history."""
    asset = specs.check_member(asset_kind, specs.ASSET_KINDS, "asset kind")
    source = specs.check_member(source_kind, specs.CARBON_SOURCES, "carbon source")
    require_non_negative(factor_g_per_kwh, "emission factor")
    day = parse_date(effective_from, "effective from")
    store.insert_audited(
        actor,
        "emission_factor",
        clean_code(code, "factor code"),
        f"{asset} {source} {factor_g_per_kwh} g/kWh from {day.isoformat()}",
        "emission_factors",
        {
            "code": clean_code(code, "factor code"),
            "asset_kind": asset,
            "source_kind": source,
            "factor_g_per_kwh": factor_g_per_kwh,
            "effective_from": day.isoformat(),
            "note": note.strip(),
        },
        "emission factor",
    )
    return get_factor(store, code)


def get_factor(store: Store, code: str) -> dict[str, Any]:
    return store.by_code(
        "SELECT code, asset_kind, source_kind, factor_g_per_kwh, "
        "effective_from, note FROM emission_factors WHERE code = ?",
        clean_code(code, "factor code"),
        "emission factor",
        "factor code",
    )


def list_factors(store: Store, asset_kind: str | None = None) -> Rows:
    asset = specs.check_member(asset_kind, specs.ASSET_KINDS, "asset kind") if asset_kind else None
    return store.filtered(
        "SELECT code, asset_kind, source_kind, factor_g_per_kwh, "
        "effective_from, note FROM emission_factors",
        [("asset_kind = ?", asset)],
        "asset_kind, effective_from",
    )


def set_target(
    store: Store,
    actor: str | None,
    code: str,
    period: str,
    target_kg_per_tonne: int,
    *,
    note: str = "",
) -> dict[str, Any]:
    """Monthly carbon-intensity target in kg CO2 per good tonne."""
    month = clean_period(period)
    if target_kg_per_tonne < 1:
        raise ValidationError("carbon target must be at least 1 kg per tonne")
    store.insert_audited(
        actor,
        "carbon_target",
        clean_code(code, "target code"),
        f"{month} {target_kg_per_tonne} kg/t",
        "carbon_targets",
        {
            "code": clean_code(code, "target code"),
            "period": month,
            "target_kg_per_tonne": target_kg_per_tonne,
            "note": note.strip(),
        },
        "carbon target",
    )
    return {
        "code": clean_code(code, "target code"),
        "period": month,
        "target_kg_per_tonne": target_kg_per_tonne,
    }


__all__ = ["get_factor", "list_factors", "set_factor", "set_target"]

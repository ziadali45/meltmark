"""Energy: meter readings per asset and consumption per heat or cycle.

Energy is integer milli-kWh and price integer cents per kWh, so an entry's
cost in milli-cents is exact; whole cents are reported with the remainder,
never rounded. Meter readings are cumulative and must not run backwards."""

from typing import Any

from meltmark import assets, heats, specs, treatment
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store, utc_now
from meltmark.units import clean_code, parse_moment, require_non_negative, require_positive


def _decorate(row: dict[str, Any]) -> dict[str, Any]:
    cost_mc = int(row["milli_kwh"]) * int(row["price_cents_per_kwh"])
    row["cost_cents"] = cost_mc // 1000
    row["cost_remainder_milli_cents"] = cost_mc % 1000
    return row


def record_meter(
    store: Store,
    actor: str | None,
    asset_kind: str,
    asset_code: str,
    reading_milli_kwh: int,
    at: str | None = None,
) -> dict[str, Any]:
    """Record one cumulative meter reading. A reading below the previous
    one, or timestamped before it, is refused: meters do not run backwards,
    and a replaced meter starts a new asset record, not a silent reset."""
    require_non_negative(reading_milli_kwh, "meter reading")
    stamp = at or utc_now()
    moment = parse_moment(stamp, "reading time")
    with store.mutation(actor) as who:
        asset = assets.get_asset(store, asset_kind, asset_code)
        previous = store.one(
            "SELECT reading_milli_kwh, recorded_at FROM meter_readings "
            "WHERE asset_kind = ? AND asset_code = ? ORDER BY recorded_at DESC, id DESC "
            "LIMIT 1",
            (asset["asset_kind"], asset["asset_code"]),
        )
        delta: int | None = None
        if previous is not None:
            if moment < parse_moment(previous["recorded_at"], "previous reading"):
                raise ValidationError("reading time is before the previous reading")
            if reading_milli_kwh < previous["reading_milli_kwh"]:
                raise ConflictError(
                    f"meter for {asset['asset_code']} reads {reading_milli_kwh} milli-kWh, "
                    f"below previous {previous['reading_milli_kwh']}"
                )
            delta = reading_milli_kwh - int(previous["reading_milli_kwh"])
        store.conn.execute(
            "INSERT INTO meter_readings (asset_kind, asset_code, reading_milli_kwh, "
            "recorded_at, actor, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (asset["asset_kind"], asset["asset_code"], reading_milli_kwh, stamp, who, utc_now()),
        )
        store.audit(
            who,
            "meter_reading",
            asset["asset_kind"],
            asset["asset_code"],
            f"{reading_milli_kwh} milli-kWh",
        )
    return {
        "asset_kind": asset["asset_kind"],
        "asset_code": asset["asset_code"],
        "reading_milli_kwh": reading_milli_kwh,
        "delta_milli_kwh": delta,
        "recorded_at": stamp,
    }


def list_meters(
    store: Store, asset_kind: str | None = None, asset_code: str | None = None
) -> list[dict[str, Any]]:
    kind = specs.check_member(asset_kind, specs.ASSET_KINDS, "asset kind") if asset_kind else None
    code = clean_code(asset_code, "asset code") if asset_code else None
    return store.rows(
        "SELECT asset_kind, asset_code, reading_milli_kwh, recorded_at, actor "
        "FROM meter_readings WHERE (? IS NULL OR asset_kind = ?) "
        "AND (? IS NULL OR asset_code = ?) ORDER BY recorded_at, id",
        (kind, kind, code, code),
    )


def record_energy(
    store: Store,
    actor: str | None,
    source_kind: str,
    source_code: str,
    milli_kwh: int,
    price_cents_per_kwh: int = 0,
    at: str | None = None,
) -> dict[str, Any]:
    """Attribute energy to one heat (its furnace) or one treatment cycle
    (its unit). Only work that has actually run can consume energy: a
    planned heat or cycle has burned nothing yet."""
    source_kind = specs.check_member(source_kind, specs.ENERGY_SOURCES, "energy source")
    require_positive(milli_kwh, "energy")
    require_non_negative(price_cents_per_kwh, "price per kWh")
    stamp = at or utc_now()
    parse_moment(stamp, "recorded at")
    with store.mutation(actor) as who:
        if source_kind == "heat":
            heat = heats.get_heat(store, source_code)
            if heat["status"] not in ("melted", "poured"):
                raise ConflictError(f"heat {heat['code']} is {heat['status']}; no energy yet")
            heat_id, cycle_id = int(heat["id"]), None
            asset_kind, asset_code = "furnace", str(heat["furnace_code"])
            source = str(heat["code"])
        else:
            cycle = treatment.get_cycle(store, source_code)
            if cycle["status"] not in ("running", "completed"):
                raise ConflictError(f"cycle {cycle['code']} is {cycle['status']}; no energy yet")
            heat_id, cycle_id = None, int(cycle["id"])
            asset_kind, asset_code = "treatment_unit", str(cycle["unit_code"])
            source = str(cycle["code"])
        entry_id = store.conn.execute(
            "INSERT INTO energy_entries (source_kind, heat_id, cycle_id, asset_kind, "
            "asset_code, milli_kwh, price_cents_per_kwh, recorded_at, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                source_kind,
                heat_id,
                cycle_id,
                asset_kind,
                asset_code,
                milli_kwh,
                price_cents_per_kwh,
                stamp,
                utc_now(),
            ),
        ).lastrowid
        store.audit(who, "energy", source_kind, source, f"{milli_kwh} milli-kWh")
    row = store.one_or_raise(
        "SELECT e.*, h.code AS heat_code, c.code AS cycle_code FROM energy_entries e "
        "LEFT JOIN heats h ON h.id = e.heat_id "
        "LEFT JOIN treatment_cycles c ON c.id = e.cycle_id WHERE e.id = ?",
        (entry_id,),
        "energy entry",
        str(entry_id),
    )
    return _decorate(row)


def list_energy(
    store: Store, source_kind: str | None = None, asset_code: str | None = None
) -> list[dict[str, Any]]:
    source = (
        specs.check_member(source_kind, specs.ENERGY_SOURCES, "energy source")
        if source_kind
        else None
    )
    code = clean_code(asset_code, "asset code") if asset_code else None
    rows = store.rows(
        "SELECT e.*, h.code AS heat_code, c.code AS cycle_code FROM energy_entries e "
        "LEFT JOIN heats h ON h.id = e.heat_id "
        "LEFT JOIN treatment_cycles c ON c.id = e.cycle_id "
        "WHERE (? IS NULL OR e.source_kind = ?) AND (? IS NULL OR e.asset_code = ?) "
        "ORDER BY e.recorded_at, e.id",
        (source, source, code, code),
    )
    return [_decorate(row) for row in rows]

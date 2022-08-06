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


def _period(since: str | None, until: str | None) -> tuple[str | None, str | None]:
    if since:
        parse_moment(since, "since")
    if until:
        parse_moment(until, "until")
    if since and until and parse_moment(until, "until") <= parse_moment(since, "since"):
        raise ValidationError("until must be after since")
    return since, until


def per_tonne(store: Store, since: str | None = None, until: str | None = None) -> dict[str, Any]:
    """Heat energy per tonne of charge, by alloy, over [since, until).
    Charge mass is summed per heat in a subquery so joining energy entries
    cannot multiply it. milli_kwh_per_tonne is exact integer division of
    milli-kWh by tonnes, floored, with the raw totals beside it."""
    since, until = _period(since, until)
    rows = store.rows(
        "SELECT a.code AS alloy_code, COUNT(DISTINCT e.heat_id) AS heats, "
        "SUM(e.milli_kwh) AS milli_kwh, "
        "SUM(e.milli_kwh * e.price_cents_per_kwh) AS cost_milli_cents "
        "FROM energy_entries e JOIN heats h ON h.id = e.heat_id "
        "JOIN alloys a ON a.id = h.alloy_id "
        "WHERE e.source_kind = 'heat' "
        "AND (? IS NULL OR e.recorded_at >= ?) AND (? IS NULL OR e.recorded_at < ?) "
        "GROUP BY a.code ORDER BY a.code",
        (since, since, until, until),
    )
    # Charge is summed over distinct heats, so several entries on one heat
    # cannot multiply its charge mass.
    charge = {
        row["alloy_code"]: int(row["charge_g"])
        for row in store.rows(
            "WITH charged AS ("
            "  SELECT DISTINCT e.heat_id FROM energy_entries e "
            "  WHERE e.source_kind = 'heat' "
            "  AND (? IS NULL OR e.recorded_at >= ?) AND (? IS NULL OR e.recorded_at < ?)"
            ") SELECT a.code AS alloy_code, SUM(c.mass_g) AS charge_g FROM charged "
            "JOIN heats h ON h.id = charged.heat_id JOIN alloys a ON a.id = h.alloy_id "
            "JOIN charge_lines c ON c.heat_id = h.id GROUP BY a.code",
            (since, since, until, until),
        )
    }
    for row in rows:
        row["charge_g"] = charge[row["alloy_code"]]
        row["milli_kwh_per_tonne"] = (
            int(row["milli_kwh"]) * 1_000_000 // int(row["charge_g"]) if row["charge_g"] else 0
        )
        row["cost_cents"] = int(row["cost_milli_cents"]) // 1000
    return {"since": since, "until": until, "by_alloy": rows}


def allocation_by_order(
    store: Store, since: str | None = None, until: str | None = None
) -> dict[str, Any]:
    """Allocate energy cost to orders. Cycle energy belongs wholly to the
    lot's order. Heat energy is split across the orders whose molds were
    allocated to that heat, in proportion to mold required mass, using
    largest-remainder so milli-cents and milli-kWh sum exactly. Heat energy
    with no allocated molds is reported as unallocated, never dropped."""
    since, until = _period(since, until)
    totals: dict[str, dict[str, int]] = {}
    unallocated = {"milli_kwh": 0, "cost_milli_cents": 0}

    def add(order: str, milli_kwh: int, cost_mc: int) -> None:
        slot = totals.setdefault(order, {"milli_kwh": 0, "cost_milli_cents": 0})
        slot["milli_kwh"] += milli_kwh
        slot["cost_milli_cents"] += cost_mc

    for row in store.rows(
        "SELECT o.code AS order_code, SUM(e.milli_kwh) AS milli_kwh, "
        "SUM(e.milli_kwh * e.price_cents_per_kwh) AS cost_mc "
        "FROM energy_entries e JOIN treatment_cycles c ON c.id = e.cycle_id "
        "JOIN lots l ON l.id = c.lot_id JOIN orders o ON o.id = l.order_id "
        "WHERE e.source_kind = 'cycle' "
        "AND (? IS NULL OR e.recorded_at >= ?) AND (? IS NULL OR e.recorded_at < ?) "
        "GROUP BY o.code",
        (since, since, until, until),
    ):
        add(row["order_code"], int(row["milli_kwh"]), int(row["cost_mc"]))
    weights: dict[int, list[tuple[str, int]]] = {}
    for row in store.rows(
        "SELECT m.heat_id, o.code AS order_code, "
        "SUM(m.cavities * m.casting_g + m.gating_g + m.riser_g) AS weight_g "
        "FROM molds m JOIN orders o ON o.id = m.order_id "
        "WHERE m.heat_id IS NOT NULL GROUP BY m.heat_id, o.code"
    ):
        weights.setdefault(int(row["heat_id"]), []).append(
            (row["order_code"], int(row["weight_g"]))
        )
    for entry in store.rows(
        "SELECT heat_id, milli_kwh, milli_kwh * price_cents_per_kwh AS cost_mc "
        "FROM energy_entries WHERE source_kind = 'heat' "
        "AND (? IS NULL OR recorded_at >= ?) AND (? IS NULL OR recorded_at < ?)",
        (since, since, until, until),
    ):
        shares = weights.get(int(entry["heat_id"]), [])
        if not shares:
            unallocated["milli_kwh"] += int(entry["milli_kwh"])
            unallocated["cost_milli_cents"] += int(entry["cost_mc"])
            continue
        total_weight = sum(weight for _, weight in shares)
        for field, key in (("milli_kwh", "milli_kwh"), ("cost_mc", "cost_milli_cents")):
            amount = int(entry[field])
            exact = [(order, amount * weight, weight) for order, weight in shares]
            given = {order: value // total_weight for order, value, _ in exact}
            leftover = amount - sum(given.values())
            ranked = sorted(exact, key=lambda item: item[1] % total_weight, reverse=True)
            for order, _, _ in ranked[:leftover]:
                given[order] += 1
            for order, value in given.items():
                slot = totals.setdefault(order, {"milli_kwh": 0, "cost_milli_cents": 0})
                slot[key] += value
    orders = [
        {
            "order_code": code,
            "milli_kwh": values["milli_kwh"],
            "cost_cents": values["cost_milli_cents"] // 1000,
            "cost_remainder_milli_cents": values["cost_milli_cents"] % 1000,
        }
        for code, values in sorted(totals.items())
    ]
    return {"since": since, "until": until, "orders": orders, "unallocated": unallocated}

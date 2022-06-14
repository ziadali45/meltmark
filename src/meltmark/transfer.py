"""JSON export/import and backup/restore.

Export uses business codes, never row ids, so a bundle can move between
databases. Import runs in one transaction with a savepoint per row: good
rows land, bad rows are reported by position and reason, and the result is
partial (exit 1) rather than a silent success."""

import os
import sqlite3
from collections.abc import Callable
from pathlib import Path
from typing import Any

from meltmark import alloys, customers, furnaces, heats, orders, specs, tooling
from meltmark.errors import MeltmarkError, StoreError, ValidationError
from meltmark.store import Store
from meltmark.units import clean_actor

BUNDLE_VERSION = 1


def export_bundle(store: Store) -> dict[str, Any]:
    # One joined query each for alloys+chemistry and heats+charge; grouping
    # happens in Python so there is no query per row.
    alloys: list[dict[str, Any]] = []
    by_code: dict[str, dict[str, Any]] = {}
    for row in store.rows(
        "SELECT a.code, a.name, a.family, a.status, a.melt_temp_c, a.pour_temp_c, "
        "c.element, c.min_bp, c.max_bp, c.target_bp FROM alloys a "
        "LEFT JOIN chemistry c ON c.alloy_id = a.id ORDER BY a.code, c.element"
    ):
        alloy = by_code.get(row["code"])
        if alloy is None:
            alloy = {
                "code": row["code"],
                "name": row["name"],
                "family": row["family"],
                "status": row["status"],
                "melt_temp_c": row["melt_temp_c"],
                "pour_temp_c": row["pour_temp_c"],
                "chemistry": [],
            }
            by_code[row["code"]] = alloy
            alloys.append(alloy)
        if row["element"] is not None:
            alloy["chemistry"].append(
                {
                    "element": row["element"],
                    "min_bp": row["min_bp"],
                    "max_bp": row["max_bp"],
                    "target_bp": row["target_bp"],
                }
            )
    return {
        "version": BUNDLE_VERSION,
        "alloys": alloys,
        "customers": store.rows("SELECT code, name, contact FROM customers ORDER BY code"),
        "tooling": store.rows(
            "SELECT t.code, t.kind, t.name, a.code AS alloy_code, t.cavities, "
            "t.material, t.status FROM tooling t "
            "LEFT JOIN alloys a ON a.id = t.alloy_id ORDER BY t.code"
        ),
        "furnaces": store.rows(
            "SELECT code, name, kind, capacity_g, status, lining_heats, lining_limit "
            "FROM furnaces ORDER BY code"
        ),
        "orders": store.rows(
            "SELECT o.code, c.code AS customer_code, a.code AS alloy_code, "
            "t.code AS tooling_code, o.part_number, o.revision, o.quantity, "
            "o.casting_weight_g, o.unit_price_cents, o.due_date, o.status "
            "FROM orders o JOIN customers c ON c.id = o.customer_id "
            "JOIN alloys a ON a.id = o.alloy_id "
            "LEFT JOIN tooling t ON t.id = o.tooling_id ORDER BY o.code"
        ),
        "heats": _export_heats(store),
    }


def _export_heats(store: Store) -> list[dict[str, Any]]:
    heats: list[dict[str, Any]] = []
    by_code: dict[str, dict[str, Any]] = {}
    for row in store.rows(
        "SELECT h.code, f.code AS furnace_code, a.code AS alloy_code, h.status, "
        "h.poured_g, h.good_g, h.returns_g, c.kind, c.description, c.mass_g, "
        "c.cost_cents_per_kg FROM heats h "
        "JOIN furnaces f ON f.id = h.furnace_id JOIN alloys a ON a.id = h.alloy_id "
        "LEFT JOIN charge_lines c ON c.heat_id = h.id ORDER BY h.code, c.id"
    ):
        heat = by_code.get(row["code"])
        if heat is None:
            heat = {
                "code": row["code"],
                "furnace_code": row["furnace_code"],
                "alloy_code": row["alloy_code"],
                "status": row["status"],
                "poured_g": row["poured_g"],
                "good_g": row["good_g"],
                "returns_g": row["returns_g"],
                "charge": [],
            }
            by_code[row["code"]] = heat
            heats.append(heat)
        if row["kind"] is not None:
            heat["charge"].append(
                {
                    "kind": row["kind"],
                    "description": row["description"],
                    "mass_g": row["mass_g"],
                    "cost_cents_per_kg": row["cost_cents_per_kg"],
                }
            )
    return heats


def _row(value: Any, section: str, index: int, fields: set[str]) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ValidationError(f"{section}[{index}] must be an object")
    unknown = set(value) - fields
    if unknown:
        raise ValidationError(f"{section}[{index}] has unknown fields: {sorted(unknown)}")
    return value


def _text(row: dict[str, Any], field: str) -> str:
    value = row.get(field)
    if not isinstance(value, str):
        raise ValidationError(f"field {field} must be text, got {value!r}")
    return value


def _int(row: dict[str, Any], field: str) -> int:
    value = row.get(field)
    if not isinstance(value, int) or isinstance(value, bool):
        raise ValidationError(f"field {field} must be an integer, got {value!r}")
    return value


def _opt_int(row: dict[str, Any], field: str) -> int | None:
    return None if row.get(field) is None else _int(row, field)


def _opt_text(row: dict[str, Any], field: str) -> str | None:
    return None if row.get(field) is None else _text(row, field)


def _import_alloy(store: Store, actor: str, raw: Any, index: int) -> None:
    row = _row(
        raw,
        "alloys",
        index,
        {"code", "name", "family", "status", "melt_temp_c", "pour_temp_c", "chemistry"},
    )
    alloys.create_alloy(
        store,
        actor,
        _text(row, "code"),
        _text(row, "name"),
        _text(row, "family"),
        _opt_int(row, "melt_temp_c"),
        _opt_int(row, "pour_temp_c"),
    )
    chemistry = row.get("chemistry", [])
    if not isinstance(chemistry, list):
        raise ValidationError(f"alloys[{index}].chemistry must be a list")
    for j, item in enumerate(chemistry):
        spec = _row(
            item, f"alloys[{index}].chemistry", j, {"element", "min_bp", "max_bp", "target_bp"}
        )
        alloys.set_chemistry(
            store,
            actor,
            _text(row, "code"),
            _text(spec, "element"),
            _int(spec, "min_bp"),
            _int(spec, "max_bp"),
            _opt_int(spec, "target_bp"),
        )
    status = row.get("status", "active")
    if status != "active":
        alloys.set_status(store, actor, _text(row, "code"), _text(row, "status"))


def _import_customer(store: Store, actor: str, raw: Any, index: int) -> None:
    row = _row(raw, "customers", index, {"code", "name", "contact"})
    customers.create_customer(
        store, actor, _text(row, "code"), _text(row, "name"), _opt_text(row, "contact") or ""
    )


def _import_tooling(store: Store, actor: str, raw: Any, index: int) -> None:
    row = _row(
        raw,
        "tooling",
        index,
        {"code", "kind", "name", "alloy_code", "cavities", "material", "status"},
    )
    tooling.create_tooling(
        store,
        actor,
        _text(row, "code"),
        _text(row, "kind"),
        _text(row, "name"),
        alloy_code=_opt_text(row, "alloy_code"),
        cavities=_int(row, "cavities") if "cavities" in row else 1,
        material=_opt_text(row, "material") or "other",
    )
    if row.get("status", "available") != "available":
        tooling.set_status(store, actor, _text(row, "code"), _text(row, "status"))


def _import_furnace(store: Store, actor: str, raw: Any, index: int) -> None:
    row = _row(
        raw,
        "furnaces",
        index,
        {"code", "name", "kind", "capacity_g", "status", "lining_heats", "lining_limit"},
    )
    furnace = furnaces.create_furnace(
        store,
        actor,
        _text(row, "code"),
        _text(row, "name"),
        _text(row, "kind"),
        _int(row, "capacity_g"),
        _opt_int(row, "lining_limit"),
    )
    # Status and lining wear are recorded state being restored, not a new
    # transition, so they are set directly and audited as an import.
    status = specs.check_member(
        _opt_text(row, "status") or "available", specs.FURNACE_STATUSES, "status"
    )
    lining = _int(row, "lining_heats") if "lining_heats" in row else 0
    if lining < 0:
        raise ValidationError("lining_heats must not be negative")
    store.conn.execute(
        "UPDATE furnaces SET status = ?, lining_heats = ? WHERE id = ?",
        (status, lining, furnace["id"]),
    )
    store.audit(actor, "import", "furnace", furnace["code"], f"status={status} lining={lining}")


def _import_order(store: Store, actor: str, raw: Any, index: int) -> None:
    row = _row(
        raw,
        "orders",
        index,
        {
            "code",
            "customer_code",
            "alloy_code",
            "tooling_code",
            "part_number",
            "revision",
            "quantity",
            "casting_weight_g",
            "unit_price_cents",
            "due_date",
            "status",
        },
    )
    order = orders.create_order(
        store,
        actor,
        _text(row, "code"),
        _text(row, "customer_code"),
        _text(row, "alloy_code"),
        _text(row, "part_number"),
        _int(row, "quantity"),
        _int(row, "casting_weight_g"),
        _int(row, "unit_price_cents"),
        tooling_code=_opt_text(row, "tooling_code"),
        revision=_opt_text(row, "revision") or "A",
        due_date=_opt_text(row, "due_date"),
    )
    # Recorded status is restored directly: re-running confirmation checks
    # against today's tooling state would reject valid historical orders.
    status = specs.check_member(_opt_text(row, "status") or "draft", specs.ORDER_STATUSES, "status")
    if status != "draft":
        store.conn.execute("UPDATE orders SET status = ? WHERE id = ?", (status, order["id"]))
        store.audit(actor, "import", "order", order["code"], f"status={status}")


def _import_heat(store: Store, actor: str, raw: Any, index: int) -> None:
    row = _row(
        raw,
        "heats",
        index,
        {
            "code",
            "furnace_code",
            "alloy_code",
            "status",
            "poured_g",
            "good_g",
            "returns_g",
            "charge",
        },
    )
    # A heat can only be created on an available furnace with an active alloy;
    # recorded heats may belong to a furnace since retired, so creation goes
    # through the domain rules only when they still hold, else the row fails
    # loudly instead of being silently rewritten.
    heat = heats.create_heat(
        store, actor, _text(row, "code"), _text(row, "furnace_code"), _text(row, "alloy_code")
    )
    charge = row.get("charge", [])
    if not isinstance(charge, list):
        raise ValidationError(f"heats[{index}].charge must be a list")
    for j, item in enumerate(charge):
        line = _row(
            item,
            f"heats[{index}].charge",
            j,
            {"kind", "description", "mass_g", "cost_cents_per_kg"},
        )
        heats.add_charge(
            store,
            actor,
            heat["code"],
            _text(line, "kind"),
            _text(line, "description"),
            _int(line, "mass_g"),
            _int(line, "cost_cents_per_kg") if "cost_cents_per_kg" in line else 0,
        )
    status = specs.check_member(
        _opt_text(row, "status") or "planned", specs.HEAT_STATUSES, "status"
    )
    if status in ("melted", "poured"):
        # Melting normally wears the lining, but the furnace row already
        # carries its recorded wear; restore it so import does not double-count.
        furnace = furnaces.get_furnace(store, _text(row, "furnace_code"))
        heats.transition(store, actor, heat["code"], "melted")
        store.conn.execute(
            "UPDATE furnaces SET lining_heats = ? WHERE id = ?",
            (furnace["lining_heats"], furnace["id"]),
        )
    if status == "poured":
        heats.record_outcome(
            store,
            actor,
            heat["code"],
            _int(row, "poured_g"),
            _int(row, "good_g"),
            _int(row, "returns_g"),
        )
    elif status == "cancelled":
        heats.transition(store, actor, heat["code"], "cancelled")


_SECTIONS: tuple[tuple[str, Callable[[Store, str, Any, int], None]], ...] = (
    ("alloys", _import_alloy),
    ("customers", _import_customer),
    ("tooling", _import_tooling),
    ("furnaces", _import_furnace),
    ("orders", _import_order),
    ("heats", _import_heat),
)


def import_bundle(store: Store, actor: str | None, bundle: Any) -> dict[str, Any]:
    """Import a bundle in one transaction, savepoint per row. Returns counts
    and per-row errors; the caller maps any error to the partial exit code."""
    who = clean_actor(actor)
    if not isinstance(bundle, dict):
        raise ValidationError("bundle must be a JSON object")
    unknown = set(bundle) - {"version", *(name for name, _ in _SECTIONS)}
    if unknown:
        raise ValidationError(f"bundle has unknown sections: {sorted(unknown)}")
    if bundle.get("version") != BUNDLE_VERSION:
        raise ValidationError(
            f"bundle version must be {BUNDLE_VERSION}, got {bundle.get('version')!r}"
        )
    imported: dict[str, int] = {}
    errors: list[dict[str, Any]] = []
    with store.transaction():
        for section, handler in _SECTIONS:
            rows = bundle.get(section, [])
            if not isinstance(rows, list):
                raise ValidationError(f"bundle section {section} must be a list")
            imported[section] = 0
            for index, raw in enumerate(rows):
                try:
                    with store.savepoint("import_row"):
                        handler(store, who, raw, index)
                except MeltmarkError as exc:
                    errors.append(
                        {"section": section, "index": index, "code": exc.code, "error": exc.message}
                    )
                else:
                    imported[section] += 1
    return {"imported": imported, "errors": errors, "partial": bool(errors)}


def backup(store: Store, destination: Path) -> dict[str, Any]:
    """Copy the database with SQLite's online backup, created 0600. Refuses
    to overwrite an existing file so a backup is never silently clobbered."""
    if destination.exists():
        raise ValidationError(f"backup destination already exists: {destination}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    target = sqlite3.connect(destination)
    try:
        os.chmod(destination, 0o600)
        store.conn.backup(target)
    except sqlite3.Error as exc:
        raise StoreError(f"backup failed: {exc}") from exc
    finally:
        target.close()
    return {"path": str(destination), "bytes": destination.stat().st_size}


def restore(source: Path, destination: Path) -> dict[str, Any]:
    """Restore a backup onto a new database path. The source must be a real
    Meltmark database (checked by opening it, which runs migrations and
    refuses unknown schema versions); the destination must not exist."""
    if not source.exists():
        raise ValidationError(f"backup source does not exist: {source}")
    if destination.exists():
        raise ValidationError(f"restore destination already exists: {destination}")
    probe = Store(source)
    try:
        counts = probe.one("SELECT COUNT(*) AS alloys FROM alloys")
    finally:
        probe.close()
    destination.parent.mkdir(parents=True, exist_ok=True)
    src = sqlite3.connect(source)
    dst = sqlite3.connect(destination)
    try:
        os.chmod(destination, 0o600)
        src.backup(dst)
    except sqlite3.Error as exc:
        raise StoreError(f"restore failed: {exc}") from exc
    finally:
        src.close()
        dst.close()
    assert counts is not None
    return {"path": str(destination), "alloys": counts["alloys"]}

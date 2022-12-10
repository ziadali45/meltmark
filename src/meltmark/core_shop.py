"""Core shop: machines, sand/binder recipes, production batches, defects,
core inventory by part, and core-to-mold assembly checks.

Production records good and scrap cores as exact counts; inventory is
derived (good production minus issues to molds), never a stored balance
that can drift from the records behind it.
"""

from typing import Any

from meltmark import specs, tooling
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store, utc_now
from meltmark.units import clean_code, clean_text, parse_date, require_non_negative


def create_machine(
    store: Store,
    actor: str | None,
    code: str,
    name: str,
    kind: str,
    capacity_per_hour: int = 0,
) -> dict[str, Any]:
    code = clean_code(code, "core machine code")
    name = clean_text(name, "core machine name")
    kind = specs.check_member(kind, specs.CORE_MACHINE_KINDS, "core machine kind")
    require_non_negative(capacity_per_hour, "capacity per hour")
    with store.audited(actor, "create", "core_machine", code) as entry:
        entry.detail = f"kind={kind}"
        store.insert_unique(
            "INSERT INTO core_machines (code, name, kind, capacity_per_hour, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (code, name, kind, capacity_per_hour, utc_now()),
            "core machine",
            code,
        )
    return get_machine(store, code)


def get_machine(store: Store, code: str) -> dict[str, Any]:
    cleaned = clean_code(code, "core machine code")
    return store.one_or_raise(
        "SELECT m.*, COUNT(p.id) AS production_batches, "
        "COALESCE(SUM(p.quantity_good), 0) AS cores_made "
        "FROM core_machines m LEFT JOIN core_production p ON p.machine_id = m.id "
        "WHERE m.code = ? GROUP BY m.id",
        (cleaned,),
        "core machine",
        cleaned,
    )


def list_machines(store: Store, status: str | None = None) -> list[dict[str, Any]]:
    wanted = (
        specs.check_member(status, specs.CORE_MACHINE_STATUSES, "machine status")
        if status
        else None
    )
    return store.rows(
        "SELECT m.*, COUNT(p.id) AS production_batches "
        "FROM core_machines m LEFT JOIN core_production p ON p.machine_id = m.id "
        "WHERE (? IS NULL OR m.status = ?) GROUP BY m.id ORDER BY m.code",
        (wanted, wanted),
    )


def set_machine_status(store: Store, actor: str | None, code: str, status: str) -> dict[str, Any]:
    status = specs.check_member(status, specs.CORE_MACHINE_STATUSES, "machine status")
    with store.audited(actor, "set_status", "core_machine", code) as entry:
        machine = get_machine(store, code)
        entry.code = machine["code"]
        entry.detail = f"status={status}"
        if machine["status"] == status:
            raise ConflictError(f"core machine {machine['code']} is already {status}")
        if machine["status"] == "retired":
            raise ConflictError(f"core machine {machine['code']} is retired")
        store.conn.execute(
            "UPDATE core_machines SET status = ? WHERE id = ?", (status, machine["id"])
        )
    return get_machine(store, code)


def create_recipe(
    store: Store,
    actor: str | None,
    code: str,
    name: str,
    binder_kind: str,
    binder_bp: int,
    moisture_bp: int = 0,
    cure_temp_c: int | None = None,
    cure_minutes: int | None = None,
) -> dict[str, Any]:
    """A core sand recipe: binder and moisture as basis points of sand
    mass, so a batch's binder grams derive exactly from its sand grams.
    Binder above 20% of sand is refused as a data-entry error, not a
    recipe any core shop runs."""
    code = clean_code(code, "core recipe code")
    name = clean_text(name, "core recipe name")
    binder_kind = specs.check_member(binder_kind, specs.BINDER_KINDS, "binder kind")
    if not 0 < binder_bp <= 2_000:
        raise ValidationError(f"binder share must be 0-20% of sand, got {binder_bp} bp")
    if not 0 <= moisture_bp <= 2_000:
        raise ValidationError(f"moisture must be 0-20% of sand, got {moisture_bp} bp")
    if cure_temp_c is not None and cure_temp_c <= 0:
        raise ValidationError(f"cure temperature must be positive, got {cure_temp_c} C")
    if cure_minutes is not None and cure_minutes <= 0:
        raise ValidationError(f"cure minutes must be positive, got {cure_minutes}")
    with store.audited(actor, "create", "core_recipe", code) as entry:
        entry.detail = f"{binder_kind} {binder_bp}bp"
        store.insert_unique(
            "INSERT INTO core_recipes (code, name, binder_kind, binder_bp, "
            "moisture_bp, cure_temp_c, cure_minutes, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                code,
                name,
                binder_kind,
                binder_bp,
                moisture_bp,
                cure_temp_c,
                cure_minutes,
                utc_now(),
            ),
            "core recipe",
            code,
        )
    return get_recipe(store, code)


def get_recipe(store: Store, code: str) -> dict[str, Any]:
    cleaned = clean_code(code, "core recipe code")
    recipe = store.one_or_raise(
        "SELECT r.*, COUNT(p.id) AS production_batches FROM core_recipes r "
        "LEFT JOIN core_production p ON p.recipe_id = r.id "
        "WHERE r.code = ? GROUP BY r.id",
        (cleaned,),
        "core recipe",
        cleaned,
    )
    recipe["binder_per_kg_sand_g"] = recipe["binder_bp"] // 10
    return recipe


def list_recipes(store: Store, status: str | None = None) -> list[dict[str, Any]]:
    wanted_status = (
        specs.check_member(status, specs.CORE_RECIPE_STATUSES, "recipe status") if status else None
    )
    return store.rows(
        "SELECT * FROM core_recipes WHERE (? IS NULL OR status = ?) ORDER BY code",
        (wanted_status, wanted_status),
    )


def retire_recipe(store: Store, actor: str | None, code: str) -> dict[str, Any]:
    with store.audited(actor, "retire", "core_recipe", code) as entry:
        recipe = get_recipe(store, code)
        entry.code = recipe["code"]
        if recipe["status"] == "retired":
            raise ConflictError(f"core recipe {recipe['code']} is already retired")
        store.conn.execute(
            "UPDATE core_recipes SET status = 'retired' WHERE id = ?", (recipe["id"],)
        )
    return get_recipe(store, code)


def recipe_binder_g(recipe: dict[str, Any], sand_g: int) -> int:
    """Binder grams a recipe calls for at a sand mass, rounded half up
    to whole grams; the one place that rounding rule lives."""
    require_non_negative(sand_g, "sand mass")
    return (sand_g * int(recipe["binder_bp"]) + 5_000) // 10_000


def record_production(
    store: Store,
    actor: str | None,
    code: str,
    part_number: str,
    quantity_good: int,
    produced_on: str,
    quantity_scrap: int = 0,
    machine_code: str | None = None,
    recipe_code: str | None = None,
    core_box_code: str | None = None,
    sand_g: int = 0,
) -> dict[str, Any]:
    """Record one core production batch for a part. A named machine must
    be available and a named recipe active; a named core box must really
    be one. Good and scrap counts are stored separately, never netted."""
    code = clean_code(code, "core production code")
    part = clean_text(part_number, "part number")
    require_non_negative(quantity_good, "good cores")
    require_non_negative(quantity_scrap, "scrap cores")
    require_non_negative(sand_g, "sand mass")
    if quantity_good + quantity_scrap == 0:
        raise ValidationError("a production batch must make at least one core")
    produced_day = parse_date(produced_on, "produced on")
    with store.audited(actor, "produce", "core_production", code) as entry:
        entry.detail = f"{part} good={quantity_good} scrap={quantity_scrap}"
        machine_id: int | None = None
        if machine_code:
            machine = get_machine(store, machine_code)
            if machine["status"] != "available":
                raise ConflictError(f"core machine {machine['code']} is {machine['status']}")
            machine_id = machine["id"]
        recipe_id: int | None = None
        if recipe_code:
            recipe = get_recipe(store, recipe_code)
            if recipe["status"] != "active":
                raise ConflictError(f"core recipe {recipe['code']} is retired")
            recipe_id = recipe["id"]
        core_box_id: int | None = None
        if core_box_code:
            box = tooling.get_tooling(store, core_box_code)
            if box["kind"] != "core_box":
                raise ValidationError(f"tooling {box['code']} is a pattern, not a core box")
            core_box_id = box["id"]
        store.insert_unique(
            "INSERT INTO core_production (code, machine_id, recipe_id, core_box_id, "
            "part_number, quantity_good, quantity_scrap, sand_g, produced_on, "
            "actor, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                code,
                machine_id,
                recipe_id,
                core_box_id,
                part,
                quantity_good,
                quantity_scrap,
                sand_g,
                produced_day.isoformat(),
                entry.actor,
                utc_now(),
            ),
            "core production",
            code,
        )
    return get_production(store, code)


def get_production(store: Store, code: str) -> dict[str, Any]:
    cleaned = clean_code(code, "core production code")
    batch = store.one_or_raise(
        "SELECT p.*, m.code AS machine_code, r.code AS recipe_code, "
        "t.code AS core_box_code FROM core_production p "
        "LEFT JOIN core_machines m ON m.id = p.machine_id "
        "LEFT JOIN core_recipes r ON r.id = p.recipe_id "
        "LEFT JOIN tooling t ON t.id = p.core_box_id WHERE p.code = ?",
        (cleaned,),
        "core production",
        cleaned,
    )
    total = batch["quantity_good"] + batch["quantity_scrap"]
    batch["quantity_total"] = total
    batch["yield_bp"] = batch["quantity_good"] * 10_000 // total
    batch["defects"] = store.rows(
        "SELECT code, reason, quantity, notes FROM core_defects "
        "WHERE production_id = ? ORDER BY code",
        (batch["id"],),
    )
    batch["defect_quantity"] = sum(row["quantity"] for row in batch["defects"])
    return batch


def list_production(
    store: Store, part_number: str | None = None, machine_code: str | None = None
) -> list[dict[str, Any]]:
    part_filter = part_number.strip() if part_number else None
    machine_filter = clean_code(machine_code, "core machine code") if machine_code else None
    rows = store.rows(
        "SELECT p.*, m.code AS machine_code, r.code AS recipe_code "
        "FROM core_production p LEFT JOIN core_machines m ON m.id = p.machine_id "
        "LEFT JOIN core_recipes r ON r.id = p.recipe_id "
        "WHERE (? IS NULL OR p.part_number = ?) AND (? IS NULL OR m.code = ?) "
        "ORDER BY p.produced_on, p.code",
        (part_filter, part_filter, machine_filter, machine_filter),
    )
    for row in rows:
        made = row["quantity_good"] + row["quantity_scrap"]
        row["yield_bp"] = row["quantity_good"] * 10_000 // made
    return rows

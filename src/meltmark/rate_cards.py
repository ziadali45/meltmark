"""Cost rate cards: the material, energy and labour rates a quotation's
cost build-up is priced from. A card is immutable once created — a rate
change is a new card — so a sent quotation's build-up never moves under
it. Retiring a card stops new quotations using it."""

from typing import Any

from meltmark import specs
from meltmark.errors import ConflictError
from meltmark.store import Store, utc_now
from meltmark.units import clean_code, clean_text, require_non_negative


def create_rate_card(
    store: Store,
    actor: str | None,
    code: str,
    name: str,
    material_cents_per_kg: int,
    energy_milli_kwh_per_kg: int,
    energy_cents_per_kwh: int,
    labour_minutes_per_unit: int,
    labour_cents_per_minute: int,
    overhead_bp: int = 0,
) -> dict[str, Any]:
    code = clean_code(code, "rate card code")
    name = clean_text(name, "rate card name")
    rates = {
        "material cost per kg": material_cents_per_kg,
        "energy per kg": energy_milli_kwh_per_kg,
        "energy price per kWh": energy_cents_per_kwh,
        "labour minutes per unit": labour_minutes_per_unit,
        "labour cost per minute": labour_cents_per_minute,
        "overhead": overhead_bp,
    }
    for label, value in rates.items():
        require_non_negative(value, label)
    if overhead_bp > 10_000:
        raise ConflictError(f"overhead {overhead_bp} bp exceeds 100%")
    with store.mutation(actor) as who:
        store.insert_unique(
            "INSERT INTO rate_cards (code, name, material_cents_per_kg, "
            "energy_milli_kwh_per_kg, energy_cents_per_kwh, labour_minutes_per_unit, "
            "labour_cents_per_minute, overhead_bp, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                code,
                name,
                material_cents_per_kg,
                energy_milli_kwh_per_kg,
                energy_cents_per_kwh,
                labour_minutes_per_unit,
                labour_cents_per_minute,
                overhead_bp,
                utc_now(),
            ),
            "rate card",
            code,
        )
        store.audit(who, "create", "rate_card", code, name)
    return get_rate_card(store, code)


def get_rate_card(store: Store, code: str) -> dict[str, Any]:
    code = clean_code(code, "rate card code")
    return store.one_or_raise("SELECT * FROM rate_cards WHERE code = ?", (code,), "rate card", code)


def require_active_rate_card(store: Store, code: str) -> dict[str, Any]:
    card = get_rate_card(store, code)
    if card["status"] != "active":
        raise ConflictError(f"rate card {card['code']} is retired")
    return card


def list_rate_cards(store: Store, status: str | None = None) -> list[dict[str, Any]]:
    wanted = specs.check_member(status, specs.RATE_CARD_STATUSES, "status") if status else None
    return store.rows(
        "SELECT r.*, COUNT(q.id) AS quotations FROM rate_cards r "
        "LEFT JOIN quotations q ON q.rate_card_id = r.id "
        "WHERE (? IS NULL OR r.status = ?) GROUP BY r.id ORDER BY r.code",
        (wanted, wanted),
    )


def retire_rate_card(store: Store, actor: str | None, code: str) -> dict[str, Any]:
    with store.mutation(actor) as who:
        card = get_rate_card(store, code)
        if card["status"] == "retired":
            raise ConflictError(f"rate card {card['code']} is already retired")
        store.conn.execute("UPDATE rate_cards SET status = 'retired' WHERE id = ?", (card["id"],))
        store.audit(who, "retire", "rate_card", card["code"])
    return get_rate_card(store, code)

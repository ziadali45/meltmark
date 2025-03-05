"""Core foundry vocabularies: orders, heats, charge materials,
assets, work orders, molds and the core shop. Split from specs.py;
specs re-exports every name so callers keep one import home."""

ORDER_STATUSES = ("draft", "confirmed", "in_production", "completed", "cancelled")
# The order state machine. Terminal states map to the empty tuple.
ORDER_TRANSITIONS: dict[str, tuple[str, ...]] = {
    "draft": ("confirmed", "cancelled"),
    "confirmed": ("in_production", "cancelled"),
    "in_production": ("completed", "cancelled"),
    "completed": (),
    "cancelled": (),
}

HEAT_STATUSES = ("planned", "melted", "poured", "cancelled")
HEAT_TRANSITIONS: dict[str, tuple[str, ...]] = {
    "planned": ("melted", "cancelled"),
    "melted": ("poured", "cancelled"),
    "poured": (),
    "cancelled": (),
}

CHARGE_KINDS = ("ingot", "scrap", "returns", "alloying", "pig_iron", "other")

# Charge-material stock kinds. Ferroalloys are stocked under their trade
# name and charged as alloying additions; every other kind charges as itself.
MATERIAL_KINDS = ("ingot", "scrap", "returns", "ferroalloy", "pig_iron", "alloying", "other")
MATERIAL_CHARGE_KIND = {"ferroalloy": "alloying"}
CONSUMPTION_MODES = ("fifo", "specified")

# Physical assets that consume energy and receive maintenance. A treatment
# unit of kind oven/furnace is the "oven" of the shop floor.
ASSET_KINDS = ("furnace", "ladle", "treatment_unit")
ENERGY_SOURCES = ("heat", "cycle")

WORK_ORDER_KINDS = ("preventive", "breakdown", "reline", "inspection")
WORK_ORDER_STATUSES = ("open", "in_progress", "completed", "cancelled")
WORK_ORDER_TRANSITIONS: dict[str, tuple[str, ...]] = {
    "open": ("in_progress", "cancelled"),
    "in_progress": ("completed", "cancelled"),
    "completed": (),
    "cancelled": (),
}

MOLD_STATUSES = ("prepared", "poured", "shakeout", "closed", "scrapped")
# A mold is poured once, shaken out once, then closed; scrapping is the
# escape hatch from any state before closing.
MOLD_TRANSITIONS: dict[str, tuple[str, ...]] = {
    "prepared": ("poured", "scrapped"),
    "poured": ("shakeout", "scrapped"),
    "shakeout": ("closed", "scrapped"),
    "closed": (),
    "scrapped": (),
}

CORE_STATUSES = ("made", "installed", "scrapped")
BINDER_KINDS = ("resin", "sodium_silicate", "oil", "clay", "other")
# Core shop. Recipes state binder and moisture in basis points of sand
# mass; production records good and scrap cores separately so yield and
# defect rates are exact counts, never rounded percentages stored back.
CORE_MACHINE_KINDS = ("cold_box", "hot_box", "shell", "co2", "manual")
CORE_MACHINE_STATUSES = ("available", "maintenance", "retired")
CORE_RECIPE_STATUSES = ("active", "retired")
CORE_DEFECT_REASONS = (
    "broken",
    "soft",
    "gas",
    "dimension",
    "surface",
    "handling",
    "other",
)

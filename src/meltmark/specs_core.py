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

LADLE_STATUSES = ("available", "in_use", "maintenance", "relining", "retired")
POUR_STATUSES = ("open", "completed", "cancelled")
# Pouring temperature must stay within this window of the alloy's stated
# pour temperature when the alloy declares one.
POUR_TEMP_TOLERANCE_C = 60

LOT_STATUSES = ("in_route", "completed", "scrapped")
# The default finishing route every casting lot follows, in order.
ROUTE_STEPS = ("shakeout", "cut_off", "grinding", "heat_treatment", "machining", "coating")
STEP_STATUSES = ("pending", "in_progress", "completed", "reworked")
TREATMENT_UNIT_KINDS = ("furnace", "oven", "quench_tank")
TREATMENT_UNIT_STATUSES = ("available", "maintenance", "retired")
TREATMENT_KINDS = ("normalizing", "annealing", "quench", "temper", "stress_relief")
CYCLE_STATUSES = ("planned", "running", "completed", "cancelled")

# Inspection plan check kinds. Dimensional values are integer micrometres,
# hardness integer Brinell HB; ndt/visual checks are judged pass/fail with
# no numeric limits.
CHECK_KINDS = ("dimensional", "hardness", "ndt", "visual")
NUMERIC_CHECK_KINDS = ("dimensional", "hardness")
PLAN_STATUSES = ("active", "retired")
INSPECTION_STATUSES = ("open", "accepted", "rejected")
RESULT_VERDICTS = ("pass", "fail")
NCR_SEVERITIES = ("minor", "major", "critical")
NCR_STATUSES = ("open", "closed")
NCR_DISPOSITIONS = ("scrap", "rework", "use_as_is", "return_to_melt")

# Crew, shifts and labour. Rates are integer cents per minute; overtime
# past the daily threshold pays time-and-a-half, kept exact in milli-cents.
# Skills gate sign-off: pouring, heat treatment and inspection decisions
# name a certified employee, recorded as attribution, not authentication.
EMPLOYEE_ROLES = ("melter", "molder", "fettler", "inspector", "maintenance", "supervisor", "other")
EMPLOYEE_STATUSES = ("active", "inactive")
SKILLS = ("pouring", "heat_treatment", "inspection", "melting", "molding", "maintenance")
LABOUR_TARGETS = ("heat", "order", "work_order", "route_step")
OVERTIME_THRESHOLD_MINUTES = 480
MAX_BOOKING_MINUTES = 960

# Safety and permits. An expired permit linked to a furnace blocks
# melting on that furnace; permits not linked to an asset are tracked
# and reported but block nothing. Emissions values are milli-units of
# the stated unit so comparisons stay exact.
INCIDENT_KINDS = ("incident", "near_miss", "injury", "environmental")
INCIDENT_SEVERITIES = ("low", "medium", "high", "critical")
INCIDENT_STATUSES = ("open", "investigating", "closed")
PERMIT_KINDS = ("hot_work", "confined_space", "electrical", "environmental", "pressure", "other")
PERMIT_STATUSES = ("active", "suspended", "revoked")
EQUIPMENT_KINDS = ("ppe", "equipment", "lifting", "fire", "ventilation")
INSPECTION_RESULTS = ("pass", "fail")

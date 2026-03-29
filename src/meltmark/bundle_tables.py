"""Entity-to-table mapping for the late plant registers.
Table names come from this closed mapping, never from
bundle content."""

REGISTER_TABLES = {
    "extinguisher": "extinguishers",
    "extinguisher_check": "extinguisher_checks",
    "extinguisher_service": "extinguisher_services",
    "steam_trap": "steam_traps",
    "trap_survey": "trap_surveys",
    "trap_repair": "trap_repairs",
    "pressure_vessel": "pressure_vessels",
    "vessel_reading": "vessel_readings",
    "vessel_examination": "vessel_examinations",
    "thermography_survey": "thermography_surveys",
    "thermography_hotspot": "thermography_hotspots",
    "saw_blade": "saw_blades",
    "blade_cuts": "blade_cuts",
    "blade_event": "blade_events",
    "moulding_flask": "moulding_flasks",
    "flask_uses": "flask_uses",
    "flask_event": "flask_events",
    "ceramic_filter": "ceramic_filters",
    "filter_use": "filter_uses",
    "ppe_item": "ppe_items",
    "ppe_issue": "ppe_issues",
    "lifting_sling": "lifting_slings",
    "sling_exam": "sling_exams",
    "thermocouple_tip": "thermocouple_tips",
    "tip_reading": "tip_readings",
    "stopper_rod": "stopper_rods",
    "rod_heat": "rod_heats",
}

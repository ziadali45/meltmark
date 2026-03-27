"""Vocabulary for the late plant registers."""

# Personal protective equipment: issued kit is tracked per
# person so replacement falls due by age and condition, not
# when the apron finally falls apart at the furnace.
PPE_KINDS = ("helmet", "gloves", "apron", "boots", "eye_protection", "hearing_protection")
PPE_STATUSES = ("in_stock", "issued", "retired")
PPE_CONDITIONS = ("good", "worn", "damaged", "lost")

# Lifting slings: rated capacity derates with sling angle,
# and thorough examination falls due by calendar, so a lift
# is planned against both numbers, not the tag alone.
SLING_KINDS = ("chain", "wire_rope", "webbing", "round_sling")
SLING_STATUSES = ("in_service", "quarantined", "retired")
SLING_RESULTS = ("pass", "advisory", "fail")

# Disposable thermocouple tips: each immersion tip reads one
# heat, and a batch whose tips fail open or read wild is
# quarantined before it misleads a pour decision.
TIP_TYPES = ("type_k", "type_s", "type_r", "type_b")
TIP_STATUSES = ("in_stock", "used", "scrapped")
TIP_VERDICTS = ("good", "open_circuit", "wild", "slow")

# Ladle stopper rods: the refractory rod and plug control
# metal flow from the ladle; heats per rod and plug wear
# decide replacement before a run-out.
ROD_MATERIALS = ("graphite", "alumina_graphite", "zirconia", "fused_silica")
ROD_STATUSES = ("in_stock", "installed", "retired")
ROD_VERDICTS = ("sound", "worn", "cracked", "failed")

# Cut-off saw blades: a blade earns its cost back cut by
# cut; sharpening restores the edge until the blade is
# scrapped, and cost per cut prices the whole life.
BLADE_KINDS = ("band", "circular", "abrasive")
BLADE_STATUSES = ("in_use", "sharpening", "spare", "scrapped")
BLADE_EVENTS = ("sharpen", "repair", "inspect")

# Moulding flasks: cope and drag boxes cycle through the
# moulding line; uses, repairs and inspections price each
# flask over its life and flag boxes due a check.
FLASK_MATERIALS = ("steel", "aluminium", "wood", "composite")
FLASK_STATUSES = ("in_use", "spare", "repair", "retired")
FLASK_EVENTS = ("inspect", "weld", "straighten", "replace_pins")

# Ceramic foam filters: single-use filters seated in the
# gating system trap inclusions; pore density and priming
# decide whether metal passes clean or the filter chokes.
FILTER_MATERIALS = ("silicon_carbide", "alumina", "zirconia", "carbon_bonded")
FILTER_STATUSES = ("in_stock", "issued", "used", "scrapped")
FILTER_VERDICTS = ("clean", "loaded", "choked", "cracked")

# Pressure vessels: wall thickness readings give a corrosion
# rate; remaining life is the margin above minimum thickness
# divided by that rate, and examinations run on their clocks.
VESSEL_KINDS = ("air_receiver", "boiler", "autoclave", "separator", "accumulator")
VESSEL_STATUSES = ("in_service", "out_of_service", "retired")
EXAMINATION_KINDS = ("visual", "hydrostatic", "ultrasonic", "internal")
EXAMINATION_RESULTS = ("pass", "conditional", "fail")

# Thermography: infrared surveys of electrical panels and
# rotating plant; delta-T over a reference point grades the
# hotspot from monitor to immediate repair.
THERMOGRAPHY_ASSETS = ("panel", "motor", "bearing", "busbar", "transformer")
HOTSPOT_SEVERITIES = ("monitor", "plan", "urgent", "immediate")

# Steam traps: a trap failed open blows live steam to the
# condensate line; failed closed waterlogs the heated plant.
TRAP_KINDS = ("thermodynamic", "float", "thermostatic", "inverted_bucket")
TRAP_STATUSES = ("in_service", "isolated", "retired")
TRAP_CONDITIONS = ("ok", "failed_open", "failed_closed", "leaking")

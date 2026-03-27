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

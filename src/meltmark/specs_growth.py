"""Growth vocabularies: non-destructive testing, mechanical testing,
microstructure, gating design and the operations added alongside
them. Split from specs.py; specs re-exports every name so callers
keep one import home."""

# Non-destructive testing. An examination covers a quantity of one
# part (optionally one lot) by one method against a named standard;
# indications are recorded while it is open and completion derives
# the result from their dispositions, never from a typed verdict.
NDT_METHODS = (
    "radiography",
    "ultrasonic",
    "magnetic_particle",
    "dye_penetrant",
    "visual",
    "eddy_current",
)
NDT_STATUSES = ("open", "completed", "cancelled")
NDT_RESULTS = ("accept", "reject", "accept_with_repair")
INDICATION_KINDS = ("crack", "porosity", "shrinkage", "inclusion", "cold_shut", "other")
INDICATION_DISPOSITIONS = ("accept", "reject", "repair", "monitor")

# Mechanical testing. A batch groups specimens from one heat or part;
# each specimen verdict is derived from measured values against the
# minima recorded with it, and the batch result from its specimens.
MECH_TEST_KINDS = ("tensile", "impact", "hardness", "bend", "fatigue")
SPECIMEN_SOURCES = ("separately_cast", "cast_on", "cut_from_casting")
MECH_BATCH_STATUSES = ("open", "completed", "cancelled")
MECH_RESULTS = ("pass", "fail")
SPECIMEN_VERDICTS = ("pass", "fail")

# Microstructure examination. A sample is rated for graphite form,
# size and nodularity plus matrix fractions; the verdict compares
# nodularity and ferrite share against targets recorded on the sample.
GRAPHITE_FORMS = ("flake", "nodular", "vermicular", "compacted", "mixed")
MICRO_SAMPLE_STATUSES = ("open", "rated", "cancelled")
MICRO_VERDICTS = ("pass", "fail")
ETCHANTS = ("nital", "picral", "klemm", "unetched", "other")

# Gating system design. A design states sprue, runner and ingate
# areas plus casting and gating mass; yield and area ratios are
# derived. Approval needs a passed trial pour on record.
GATING_SYSTEMS = ("pressurised", "unpressurised", "stepped", "other")
GATING_DESIGN_STATUSES = ("draft", "approved", "retired")
GATING_TRIAL_VERDICTS = ("pass", "fail")

# Thermal analysis cooling curves. A sample cup records temperature
# points over time; analysis derives the liquidus arrest, cooling
# rate and a verdict against the liquidus window on the sample.
CURVE_SAMPLE_STATUSES = ("recording", "analysed", "cancelled")
CURVE_VERDICTS = ("in_window", "below_window", "above_window")
CUP_KINDS = ("plain", "tellurium", "other")

# Material declarations. A declaration for a part lists substances
# with masses against the part weight; prohibited share derives from
# substance masses and submission refuses any prohibited substance.
DECLARATION_STATUSES = ("draft", "submitted", "accepted", "rejected")
SUBSTANCE_CATEGORIES = ("declarable", "prohibited", "other")

# Lifting equipment. Slings, shackles and hooks carry a rated load
# and an inspection interval; a failed inspection quarantines the
# item, a passed one sets the next due date from the interval.
LIFTING_KINDS = ("sling", "shackle", "chain_block", "crane_hook", "spreader", "other")
LIFTING_STATUSES = ("in_service", "quarantined", "retired")
LIFTING_RESULTS = ("pass", "fail")

# Vibration surveys. Readings state velocity in milli-mm/s at a
# measurement point; the zone derives from thresholds recorded on
# the survey, and the survey zone is its worst reading zone.
VIBRATION_ZONES = ("A", "B", "C", "D")
SURVEY_STATUSES = ("open", "closed")
MEASUREMENT_AXES = ("horizontal", "vertical", "axial")

# Lubricant oil analysis. A sample states viscosity and water
# against limits recorded on the sample, plus wear-metal readings;
# the verdict derives from every limit at report time.
OIL_SAMPLE_STATUSES = ("open", "reported")
OIL_VERDICTS = ("normal", "caution", "critical")
WEAR_METALS = ("iron", "copper", "lead", "tin", "aluminium", "chromium", "silicon", "sodium")

# Kaizen suggestions. A suggestion is evaluated, then implemented
# through recorded actions; annual saving is stated in cents and
# only counts once implementation completes.
KAIZEN_STATUSES = ("submitted", "approved", "implementing", "implemented", "rejected")
KAIZEN_CATEGORIES = ("safety", "quality", "cost", "delivery", "morale", "environment")

# 5S workplace audits. Each pillar scores 0..5 once per audit; the
# total, percentage and weakest pillar derive from pillar scores.
FIVE_S_PILLARS = ("sort", "set_in_order", "shine", "standardize", "sustain")
FIVE_S_STATUSES = ("open", "closed")

# Respirable silica exposure sampling. Readings state concentration
# in micrograms per cubic metre over sampled minutes; the 8-hour
# time-weighted average and verdict derive from the readings
# against the limit recorded on the sample.
SILICA_TASKS = (
    "shakeout",
    "cleaning",
    "molding",
    "core_making",
    "finishing",
    "maintenance",
    "other",
)
SILICA_STATUSES = ("open", "reported")
SILICA_VERDICTS = ("within", "action_level", "over_limit")

# Noise dosimetry. Readings state sound level in whole decibels
# over sampled minutes; dose and the 8-hour TWA derive from the
# criterion level and exchange rate recorded on the survey.
NOISE_TASKS = ("furnace", "shakeout", "grinding", "fettling", "molding", "maintenance", "other")
NOISE_STATUSES = ("open", "reported")
NOISE_VERDICTS = ("within", "action_level", "over_dose")

# Heat-stress WBGT surveys. Readings state wet-bulb globe
# temperature in milli-degrees over sampled minutes; the weighted
# average derives against the limit for the metabolic category
# and acclimatisation recorded on the survey.
METABOLIC_CATEGORIES = ("light", "moderate", "heavy", "very_heavy")
HEAT_STRESS_STATUSES = ("open", "reported")
HEAT_STRESS_VERDICTS = ("within", "near_limit", "over_limit")

# Respirator fit testing. Each exercise records a fit factor for
# quantitative tests or a pass/fail for qualitative ones; the
# overall factor is the harmonic mean across exercises and the
# verdict compares it with the factor the facepiece requires.
RESPIRATOR_KINDS = ("half_mask", "full_face", "powered")
FIT_METHODS = ("quantitative", "qualitative")
FIT_EXERCISES = (
    "normal_breathing",
    "deep_breathing",
    "head_side_to_side",
    "head_up_and_down",
    "talking",
    "grimace",
    "bending_over",
    "normal_breathing_repeat",
)
FIT_STATUSES = ("open", "reported")
FIT_VERDICTS = ("pass", "fail")

# Lockout/tagout: one procedure per equipment item, listing every
# energy source with its isolation point and verification step. A
# procedure activates only when each source is fully described,
# and a passed periodic audit sets the next annual review.
LOTO_ENERGY_KINDS = (
    "electrical",
    "hydraulic",
    "pneumatic",
    "gravity",
    "thermal",
    "chemical",
    "stored",
)
LOTO_STATUSES = ("draft", "active", "retired")
LOTO_AUDIT_RESULTS = ("pass", "fail")

# Hot-work permits: welding, cutting and grinding outside the
# designated hot-work area run under a time-boxed permit. Every
# required check must pass before work starts, and the fire watch
# stays at least thirty minutes after the work ends.
HOT_WORK_KINDS = ("welding", "cutting", "grinding", "torch_heating")
HOT_WORK_STATUSES = ("issued", "active", "closed")
HOT_WORK_CHECKS = (
    "gas_test",
    "combustibles_cleared",
    "extinguisher_present",
    "fire_watch_assigned",
    "drains_covered",
)
HOT_WORK_CHECK_RESULTS = ("pass", "fail")

# Dust-collector (baghouse) inspections: differential pressure is
# the headline number. Too low suggests torn bags or a leak, too
# high blinded bags; component findings decide the rest.
COLLECTOR_COMPONENTS = ("bags", "cages", "ductwork", "hopper", "fan", "dampers", "valves")
COLLECTOR_CONDITIONS = ("ok", "worn", "damaged")
COLLECTOR_VERDICTS = ("normal", "watch", "action_required")
DUST_STATUSES = ("open", "reported")

# Forklift pre-shift inspections: the operator walks the truck
# before the shift and records a condition per component. One
# critical finding takes the truck out of service on the spot.
FORKLIFT_COMPONENTS = (
    "forks",
    "mast_chains",
    "tires",
    "brakes",
    "steering",
    "horn",
    "lights",
    "hydraulic_leaks",
    "seatbelt",
    "data_plate",
)
FORKLIFT_CONDITIONS = ("ok", "defect", "critical")
FORKLIFT_VERDICTS = ("fit", "repair_scheduled", "out_of_service")
FORKLIFT_STATUSES = ("open", "reported")

# Heat sequencing: a plan orders heats on one furnace for one day.
# Changeover between alloy families costs minutes and flush metal;
# the sequence score weighs changeover, flush and tardiness so an
# optimiser can rank orders without hiding any of the three.
SEQUENCE_STATUSES = ("draft", "optimised", "released", "cancelled")
SEQUENCE_STEP_STATUSES = ("planned", "done", "skipped")

# Charge optimisation: a plan states total mass and a chemistry
# window for one element; candidates state cost and element content.
# The solver prices exact two- and three-material blends that hit
# the window, so the cheapest feasible mix is derived, not guessed.
CHARGE_PLAN_STATUSES = ("draft", "optimised", "released", "cancelled")

# Cooling water: towers and closed loops serving furnace coils and
# quench tanks. Chemistry is judged against the limits recorded on
# each system; cycles of concentration derive from conductivity of
# circulating water over makeup water, never stated by hand.
COOLING_SYSTEM_KINDS = ("tower", "closed_loop", "once_through", "chiller")
COOLING_SYSTEM_STATUSES = ("active", "standby", "maintenance", "retired")
WATER_TEST_VERDICTS = ("within", "watch", "action_required")
WATER_TREATMENT_KINDS = (
    "biocide",
    "corrosion_inhibitor",
    "acid_dose",
    "softener_salt",
    "blowdown",
    "filter_change",
)

# Compressed air: compressors, dryers and the leak register.
# A leak's flow is estimated from orifice size and header pressure
# with the square-root pressure rule stated in air.py, and its
# annual energy cost derives from the compressor's specific power,
# so repair priority is priced rather than guessed.
COMPRESSOR_KINDS = ("rotary_screw", "reciprocating", "centrifugal", "vane")
COMPRESSOR_STATUSES = ("running", "standby", "maintenance", "retired")
LEAK_STATUSES = ("open", "scheduled", "repaired", "accepted")
LEAK_SEVERITIES = ("minor", "moderate", "major", "critical")

# Burners and gas trains: combustion equipment on holding and
# heat-treatment furnaces. A flue-gas reading derives excess air
# from oxygen and judges combustion against the burner's recorded
# oxygen window and carbon-monoxide ceiling, so efficiency drift
# and unsafe incomplete combustion are both visible.
BURNER_KINDS = ("nozzle_mix", "premix", "recuperative", "regenerative", "oxy_fuel")
BURNER_STATUSES = ("firing", "standby", "maintenance", "retired")
FLUE_VERDICTS = ("efficient", "watch", "inefficient", "unsafe")
SAFETY_TEST_KINDS = (
    "flame_failure",
    "gas_pressure_low",
    "gas_pressure_high",
    "air_pressure",
    "purge_timer",
    "valve_proving",
)
SAFETY_TEST_RESULTS = ("pass", "fail")

# Quench systems: oil, water and polymer baths for heat treatment.
# A bath test judges temperature, concentration and agitation
# against the limits recorded on the tank, because quench severity
# drifts with all three and hardness results follow the bath.
QUENCH_MEDIA = ("oil", "water", "polymer", "salt", "air")
QUENCH_TANK_STATUSES = ("in_service", "standby", "maintenance", "retired")
QUENCH_VERDICTS = ("within", "watch", "action_required")

# Shot blast and surface preparation: blast machines, media
# condition and cleanliness grades. Media breakdown is tracked by
# operating mix: working mix hardness and size distribution decide
# whether the surface profile stays in specification.
BLAST_MACHINE_KINDS = ("wheel", "air", "tumble", "table", "hanger")
BLAST_MACHINE_STATUSES = ("running", "standby", "maintenance", "retired")
CLEANLINESS_GRADES = ("sa1", "sa2", "sa2_5", "sa3", "commercial", "brush_off")
MEDIA_KINDS = ("steel_shot", "steel_grit", "cast_iron_grit", "garnet", "aluminium_oxide")

# Induction coils: water-cooled copper coils and their insulation
# condition. Insulation resistance and cooling-water outlet
# temperature judge coil health; a falling resistance trend is the
# early warning before a ground fault stops the furnace.
COIL_STATUSES = ("in_service", "standby", "maintenance", "retired")
COIL_VERDICTS = ("healthy", "watch", "action_required")

# Coating line: paint and powder coating of finished castings.
# Dry-film thickness is judged against the window recorded on the
# line, and cure-oven temperature against its recorded window, so
# under-cure and thin film are caught at the line, not by claim.
COATING_KINDS = ("powder", "wet_paint", "e_coat", "galvanising", "primer")
COATING_LINE_STATUSES = ("running", "standby", "maintenance", "retired")
COATING_VERDICTS = ("within", "watch", "action_required")

# Sand reclamation: thermal and mechanical reclamation of used
# foundry sand. Recovery rate and loss-on-ignition of the
# reclaimed sand judge whether it can return to core making or
# must be diluted with new sand.
RECLAIMER_KINDS = ("thermal", "mechanical", "wet", "combined")
RECLAIMER_STATUSES = ("running", "standby", "maintenance", "retired")
RECLAIM_VERDICTS = ("within", "watch", "action_required")

# Core storage: made cores waiting for moulding. Humidity and
# age degrade binder strength, so each store records its humidity
# ceiling and shelf life; batches past either are flagged for
# bake-out or scrap before they reach a mould.
CORE_STORE_STATUSES = ("open", "closed", "retired")
CORE_BATCH_STATUSES = ("stored", "issued", "baked", "scrapped")
CORE_STORAGE_VERDICTS = ("within", "watch", "action_required")

# Fettling cells: grinding and trimming of castings after
# shakeout. Wheel condition and dust extraction decide whether a
# cell may run; a wheel past its recorded diameter floor or a
# failed extraction check stops the cell.
FETTLING_CELL_STATUSES = ("running", "standby", "maintenance", "retired")
WHEEL_KINDS = ("snagging", "bench", "angle", "belt", "disc")
WHEEL_CHECK_RESULTS = ("pass", "watch", "fail")

# Shakeout: separating castings from moulding sand. Casting
# temperature at shakeout decides distortion and sand burn-on
# risk, so each line records its shakeout temperature ceiling
# and sand return is tracked against moulding demand.
SHAKEOUT_LINE_STATUSES = ("running", "standby", "maintenance", "retired")
SHAKEOUT_VERDICTS = ("within", "watch", "action_required")

# Dispatch yard: loading bays where finished castings leave.
# Each bay records its vehicle weight limit; a loading above the
# limit, or a failed restraint check, stops the vehicle leaving
# until it is corrected and rechecked.
BAY_STATUSES = ("open", "closed", "maintenance", "retired")
LOADING_VERDICTS = ("within", "watch", "action_required")
RESTRAINT_RESULTS = ("pass", "fail")

# Pattern shop: storage racks, pattern condition inspections,
# repairs and loans to moulding. A pattern with a failed latest
# inspection, or past its inspection interval, is flagged before
# it can produce a defective mould.
RACK_STATUSES = ("open", "closed", "retired")
PATTERN_CONDITIONS = ("good", "watch", "repair_needed")
PATTERN_REPAIR_STATUSES = ("open", "in_progress", "done", "cancelled")
PATTERN_LOAN_STATUSES = ("out", "returned", "overdue")

# Casting simulation: a run predicts shrinkage and porosity for one
# part and alloy before tooling is cut. Findings must be
# dispositioned before a run can be approved, and poured actuals
# are compared against the prediction so model error is measured.
SIMULATION_STATUSES = ("draft", "complete", "approved", "rejected")
SIMULATION_FINDING_KINDS = (
    "shrinkage",
    "porosity",
    "hot_spot",
    "misrun",
    "cold_shut",
    "gas",
)
SIMULATION_DISPOSITIONS = ("open", "accepted", "mitigated")
SIMULATION_VERDICTS = ("accurate", "watch", "inaccurate")

# Local exhaust ventilation: hoods over shakeout, fettling and
# pouring capture fume at source. A hood whose measured face
# velocity falls well under its design velocity is not capturing,
# whatever the fan sounds like, and is flagged until restored.
LEV_HOOD_KINDS = ("capture", "enclosing", "receiving", "downdraft")
LEV_HOOD_STATUSES = ("running", "standby", "maintenance", "retired")
LEV_VERDICTS = ("pass", "watch", "fail")
LEV_FILTER_KINDS = ("bag", "cartridge", "hepa", "carbon")

# Lubrication: every bearing, gearbox and slideway has a point
# with a lubricant, a dose and an interval. A point past its
# interval is running dry on a schedule nobody chose, and a
# completion that finds contamination is a defect signal, not
# routine servicing.
LUBE_KINDS = ("grease", "oil", "oil_mist", "dry_film")
LUBE_POINT_STATUSES = ("active", "paused", "retired")
LUBE_CONDITIONS = ("ok", "low", "contaminated", "dry")

# Bulk gas: oxygen, nitrogen, argon and propane arrive by tanker
# into yard tanks. Level is deliveries minus metered consumption,
# never a guess from the gauge, and a tank under its reorder
# point is flagged before the melt shop finds out the hard way.
BULK_GASES = ("oxygen", "nitrogen", "argon", "carbon_dioxide", "propane")
GAS_TANK_STATUSES = ("in_service", "isolated", "retired")
GAS_EVENT_KINDS = ("delivery", "consumption", "adjustment")

# Degassing: rotary impellers and porous plugs strip dissolved
# hydrogen from aluminium before pouring. A treatment is judged
# by hydrogen before and after, not by minutes run, and a melt
# still above its hydrogen limit after treatment is not ready
# to pour however long the rotor spun.
DEGASSER_KINDS = ("rotary_impeller", "porous_plug", "lance")
DEGASSER_STATUSES = ("available", "in_use", "maintenance", "retired")
DEGAS_VERDICTS = ("ready", "watch", "not_ready")

# Shell room: investment-casting ceramic shells are built layer
# by layer on wax patterns. A shell is ready only when its
# recorded layers reach the target for the part; a shell short
# of layers or rushed through drying cracks at dewax, so layer
# count and drying minutes are recorded per coat, not assumed.
SHELL_BUILD_STATUSES = ("building", "drying", "ready", "scrapped")
SHELL_LAYER_KINDS = ("prime", "backup", "seal")

# Metal surcharge: casting prices carry a surcharge that tracks
# a published metal index against an agreed base. The index
# series is recorded period by period so a surcharge quoted
# today can be re-derived months later from the same numbers,
# not from whoever remembers the spreadsheet.
SURCHARGE_METALS = ("aluminium", "copper", "zinc", "nickel", "iron", "manganese")
SURCHARGE_INDEX_STATUSES = ("active", "suspended", "retired")

# Consignment stock: castings held at the customer site, still
# owned by the foundry until withdrawn into their line. Stock
# is deliveries minus withdrawals, reconciled against counts;
# a withdrawal beyond recorded stock means the paperwork, not
# the shelf, is wrong.
CONSIGNMENT_STATUSES = ("active", "suspended", "closed")
CONSIGNMENT_EVENT_KINDS = ("delivery", "withdrawal", "return", "count")

# Carriers and freight: castings leave on booked lanes at a
# quoted price; the invoice is checked against the quote and
# late or damaged arrivals become claims with a recovery, so
# freight cost per lane is measured, not remembered.
CARRIER_KINDS = ("road", "rail", "sea", "air", "courier")
CARRIER_STATUSES = ("active", "suspended", "retired")
FREIGHT_BOOKING_STATUSES = ("booked", "in_transit", "delivered", "claimed", "closed")
FREIGHT_CLAIM_KINDS = ("damage", "loss", "delay", "shortage")
FREIGHT_CLAIM_STATUSES = ("open", "accepted", "rejected", "settled")

# Core shooters: cold-box cores are blown with amine-cured
# sand; shot yield, amine use per core and scrubber outlet
# readings decide whether the core shop is in control or
# quietly making scrap and emissions.
SHOOTER_KINDS = ("cold_box", "hot_box", "shell", "inorganic")
SHOOTER_STATUSES = ("available", "in_use", "maintenance", "retired")
SCRUBBER_VERDICTS = ("pass", "watch", "fail")

# Health surveillance: exposure programmes enrol crew by
# employee code, tests fall due on an interval, and a refer
# result opens a follow-up that stays visible until closed.
# Records hold programme facts only, never diagnoses.
SURVEILLANCE_KINDS = ("noise", "dust", "vibration", "skin", "respiratory")
SURVEILLANCE_STATUSES = ("active", "paused", "closed")
SURVEILLANCE_RESULTS = ("pass", "review", "refer")
REFERRAL_STATUSES = ("open", "booked", "closed")

# Tool crib: shared hand tools and gauges are issued to a
# person or job and returned in a recorded condition; overdue
# and damaged returns stay visible until resolved.
CRIB_ITEM_KINDS = ("hand_tool", "gauge", "power_tool", "lifting", "other")
CRIB_ITEM_STATUSES = ("available", "issued", "repair", "retired")
CRIB_CONDITIONS = ("good", "worn", "damaged", "lost")

# Wax room: investment-casting wax patterns are injected at a
# controlled temperature from virgin and reclaimed wax; batch
# ash and injection yield decide whether patterns hold size.
WAX_KINDS = ("virgin", "reclaimed", "runner", "soluble")
WAX_BATCH_STATUSES = ("available", "in_use", "quarantined", "exhausted")
INJECTOR_STATUSES = ("available", "in_use", "maintenance", "retired")

# Die casting: high-pressure cells run dies for a counted
# number of shots before the die needs service; shot yield,
# cycle time and die temperature decide cell health.
DIE_CELL_STATUSES = ("available", "running", "maintenance", "retired")
DIE_STATUSES = ("available", "mounted", "service", "retired")

# Grinding wheels: a wheel wears toward its discard diameter;
# dressing restores the face, ring tests gate mounting.
GRIND_WHEEL_KINDS = ("straight", "cup", "dish", "cut_off", "mounted_point")
GRIND_WHEEL_STATUSES = ("in_stock", "mounted", "quarantined", "discarded")
RING_TEST_VERDICTS = ("pass", "fail")

# Returnable packaging: stillages and pallets go out on deposit
# and come back; the balance owed is units out times deposit.
RETURNABLE_KINDS = ("stillage", "pallet", "crate", "dunnage")
RETURNABLE_MOVEMENTS = ("out", "back", "lost", "scrapped")

# Visitor and contractor passes: a pass is signed in and out;
# anyone still on site past the pass expiry is an overstay.
PASS_KINDS = ("visitor", "contractor", "driver", "auditor")
PASS_STATUSES = ("issued", "on_site", "left", "revoked")

# Pattern-store climate: wooden patterns warp outside a humidity
# and temperature band; readings outside it are excursions.
CLIMATE_VERDICTS = ("in_band", "watch", "excursion")

# Refractory brick store: bricks age in storage and must be dried
# before use; stock below the reorder level risks a reline delay.
BRICK_KINDS = ("fireclay", "high_alumina", "magnesia", "silica", "insulating")

# Paint booths: face velocity and filter pressure drop decide
# whether overspray is captured; loaded filters are changed.
BOOTH_STATUSES = ("running", "maintenance", "retired")
BOOTH_VERDICTS = ("pass", "watch", "fail")

# Bundle import runs: a complete run makes re-importing the
# same bundle a no-op; a partial run may be retried.
IMPORT_RUN_STATUSES = ("complete", "partial")

# Fire extinguishers: monthly visual checks, annual service
# and five-year pressure tests keep a unit legally in service.
EXTINGUISHER_KINDS = ("powder", "co2", "foam", "water", "wet_chemical")
EXTINGUISHER_STATUSES = ("in_service", "discharged", "maintenance", "retired")
EXTINGUISHER_VERDICTS = ("pass", "watch", "fail")
EXTINGUISHER_SERVICES = ("annual", "pressure_test", "refill", "repair")

# Steam traps: a trap failed open blows live steam to the
# condensate line; failed closed waterlogs the heated plant.
TRAP_KINDS = ("thermodynamic", "float", "thermostatic", "inverted_bucket")
TRAP_STATUSES = ("in_service", "isolated", "retired")
TRAP_CONDITIONS = ("ok", "failed_open", "failed_closed", "leaking")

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

"""Bundle import for laboratory sections: NDT examinations,
mechanical test batches and microstructure samples. Recorded state
is restored by business code without re-applying effects."""

from meltmark import specs
from meltmark.bundle_rows import ALLOY_CODE0_FIELD as _ALLOY_CODE0
from meltmark.bundle_rows import APPROVED_BY_FIELD as _APPROVED_BY
from meltmark.bundle_rows import APPROVED_ON_FIELD as _APPROVED_ON
from meltmark.bundle_rows import COMPLETED_FIELD as _COMPLETED
from meltmark.bundle_rows import EXAMINED_FIELD as _EXAMINED
from meltmark.bundle_rows import OPT_HEAT_FIELD as _OPT_HEAT
from meltmark.bundle_rows import OPT_LOT_FIELD as _OPT_LOT
from meltmark.bundle_rows import PART0_FIELD as _PART0
from meltmark.bundle_rows import PART_FIELD as _PART
from meltmark.bundle_rows import Handler, coded_section, event_section

NDT_SECTIONS: tuple[tuple[str, Handler], ...] = (
    coded_section(
        "ndt_examinations",
        "ndt_examination",
        (
            _OPT_LOT,
            _PART,
            ("method", "member", specs.NDT_METHODS, None),
            ("standard", "text0"),
            ("inspector", "text0"),
            _EXAMINED,
            ("quantity", "int"),
            ("status", "member", specs.NDT_STATUSES, "open"),
            ("result", "opt_member", specs.NDT_RESULTS),
            _COMPLETED,
        ),
    ),
    event_section(
        "ndt_indications",
        "ndt_indication",
        (
            ("examination_id", "ref", "ndt_examination", "examination_code"),
            ("kind", "member", specs.INDICATION_KINDS, None),
            ("size_milli_mm", "int0"),
            ("location", "text0"),
            ("disposition", "member", specs.INDICATION_DISPOSITIONS, None),
        ),
    ),
)


MECHANICAL_SECTIONS: tuple[tuple[str, Handler], ...] = (
    coded_section(
        "mech_test_batches",
        "mech_test_batch",
        (
            _OPT_HEAT,
            _PART0,
            _ALLOY_CODE0,
            ("standard", "text0"),
            ("lab", "text0"),
            ("tested_on", "text"),
            ("status", "member", specs.MECH_BATCH_STATUSES, "open"),
            ("result", "opt_member", specs.MECH_RESULTS),
            _COMPLETED,
        ),
    ),
    event_section(
        "mech_specimens",
        "mech_specimen",
        (
            ("batch_id", "ref", "mech_test_batch", "batch_code"),
            ("kind", "member", specs.MECH_TEST_KINDS, None),
            ("source", "member", specs.SPECIMEN_SOURCES, None),
            ("tensile_mpa", "opt_int"),
            ("yield_mpa", "opt_int"),
            ("elongation_bp", "opt_int"),
            ("hardness_hb", "opt_int"),
            ("impact_j", "opt_int"),
            ("min_tensile_mpa", "int0"),
            ("min_yield_mpa", "int0"),
            ("min_elongation_bp", "int0"),
            ("verdict", "member", specs.SPECIMEN_VERDICTS, None),
        ),
    ),
)


MICROSTRUCTURE_SECTIONS: tuple[tuple[str, Handler], ...] = (
    coded_section(
        "micro_samples",
        "micro_sample",
        (
            _OPT_HEAT,
            _PART0,
            _ALLOY_CODE0,
            ("location", "text0"),
            ("etchant", "member", specs.ETCHANTS, "nital"),
            ("prepared_on", "text"),
            ("target_nodularity_bp", "int0"),
            ("ferrite_min_bp", "int0"),
            ("ferrite_max_bp", "int"),
            ("status", "member", specs.MICRO_SAMPLE_STATUSES, "open"),
            ("verdict", "opt_member", specs.MICRO_VERDICTS),
            ("rated_on", "opt_text"),
        ),
    ),
    event_section(
        "micro_fields",
        "micro_field",
        (
            ("sample_id", "ref", "micro_sample", "sample_code"),
            ("magnification", "int"),
            ("graphite_form", "member", specs.GRAPHITE_FORMS, None),
            ("graphite_size", "int"),
            ("nodularity_bp", "int"),
            ("ferrite_bp", "int"),
            ("pearlite_bp", "int"),
        ),
    ),
)


GATING_SECTIONS: tuple[tuple[str, Handler], ...] = (
    coded_section(
        "gating_designs",
        "gating_design",
        (
            _PART,
            ("revision", "text"),
            ("system", "member", specs.GATING_SYSTEMS, None),
            ("sprue_area_mm2", "int"),
            ("runner_area_mm2", "int"),
            ("ingate_area_mm2", "int"),
            ("casting_g", "int"),
            ("gating_g", "int"),
            ("pour_time_s", "int0"),
            ("status", "member", specs.GATING_DESIGN_STATUSES, "draft"),
            _APPROVED_BY,
            _APPROVED_ON,
        ),
    ),
    event_section(
        "gating_trials",
        "gating_trial",
        (
            ("design_id", "ref", "gating_design", "design_code"),
            _OPT_HEAT,
            ("poured_on", "text"),
            ("molds_poured", "int"),
            ("molds_good", "int"),
            ("misruns", "int0"),
            ("verdict", "member", specs.GATING_TRIAL_VERDICTS, None),
        ),
    ),
)


THERMAL_SECTIONS: tuple[tuple[str, Handler], ...] = (
    coded_section(
        "curve_samples",
        "curve_sample",
        (
            _OPT_HEAT,
            _ALLOY_CODE0,
            ("cup_kind", "member", specs.CUP_KINDS, "plain"),
            ("sampled_on", "text"),
            ("liquidus_min_c", "int0"),
            ("liquidus_max_c", "int"),
            ("status", "member", specs.CURVE_SAMPLE_STATUSES, "recording"),
            ("verdict", "opt_member", specs.CURVE_VERDICTS),
            ("liquidus_c", "opt_int"),
        ),
    ),
    event_section(
        "curve_points",
        "curve_point",
        (
            ("sample_id", "ref", "curve_sample", "sample_code"),
            ("elapsed_s", "int"),
            ("temp_c", "int"),
        ),
    ),
)

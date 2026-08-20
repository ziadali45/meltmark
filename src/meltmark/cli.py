"""Thin CLI: parse, call the domain, format. Exit codes: 0 answered,
1 negative/partial answer, 2 unusable input or environment. Command groups
register their own parsers and handlers; this module only assembles them."""

from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path
from types import ModuleType
from typing import Any, cast

from meltmark import (
    __version__,
    backup,
    cli_adjustment_analytics,
    cli_agreements,
    cli_air,
    cli_apqp,
    cli_audit,
    cli_audit_analytics,
    cli_backlog,
    cli_billing,
    cli_blades,
    cli_blast,
    cli_booths,
    cli_bricks,
    cli_burners,
    cli_calibration,
    cli_campaigns,
    cli_capacity,
    cli_carbon,
    cli_characteristics,
    cli_charge,
    cli_charge_analytics,
    cli_claims,
    cli_climate,
    cli_coating,
    cli_coils,
    cli_commercial,
    cli_complaint_analytics,
    cli_complaints,
    cli_containment,
    cli_cooling,
    cli_core_shop,
    cli_core_store,
    cli_costs,
    cli_counts,
    cli_credit_analytics,
    cli_crew,
    cli_customer,
    cli_declarations,
    cli_demand,
    cli_deviations,
    cli_die_casting,
    cli_dispatch,
    cli_documents,
    cli_drift,
    cli_dust,
    cli_eight_d,
    cli_energy,
    cli_energy_mgmt,
    cli_engineering,
    cli_environment,
    cli_extinguishers,
    cli_fettling,
    cli_filters,
    cli_first_article,
    cli_five_s,
    cli_flasks,
    cli_fmea,
    cli_forklift,
    cli_fulfilment,
    cli_gating,
    cli_grinding,
    cli_handover,
    cli_heat_stress,
    cli_heat_treatment,
    cli_hot_work,
    cli_inspection,
    cli_internal_audit,
    cli_invoice_analytics,
    cli_kaizen,
    cli_lab,
    cli_lead_time,
    cli_lifting,
    cli_lines,
    cli_load,
    cli_loto,
    cli_lots,
    cli_lpa,
    cli_maintenance,
    cli_materials,
    cli_mechanical,
    cli_melt,
    cli_microstructure,
    cli_molding,
    cli_msa,
    cli_ndt,
    cli_noise,
    cli_oee,
    cli_oil,
    cli_orders,
    cli_packaging,
    cli_pareto,
    cli_passes,
    cli_pattern,
    cli_pattern_racks,
    cli_payment_analytics,
    cli_pipeline,
    cli_planning,
    cli_plant,
    cli_pouring,
    cli_ppap,
    cli_ppe,
    cli_pressure_vessels,
    cli_purchasing,
    cli_quality,
    cli_quality_costs,
    cli_quench,
    cli_recall,
    cli_receipt_analytics,
    cli_reclaim,
    cli_reference,
    cli_refractory,
    cli_reliability,
    cli_requirements,
    cli_respirator,
    cli_return_analytics,
    cli_rma,
    cli_rods,
    cli_safety,
    cli_sand,
    cli_scheduling,
    cli_scorecards,
    cli_scrap_analytics,
    cli_sequence,
    cli_shakeout,
    cli_shipment_analytics,
    cli_shooter,
    cli_silica,
    cli_simulation,
    cli_skills_gap,
    cli_slings,
    cli_spc,
    cli_spend,
    cli_steam_traps,
    cli_supplier_dev,
    cli_supplier_quality,
    cli_surveillance,
    cli_switching,
    cli_system,
    cli_thermal,
    cli_thermography,
    cli_tips,
    cli_tool_crib,
    cli_training,
    cli_training_analytics,
    cli_transit,
    cli_treatment,
    cli_trials,
    cli_uncertainty,
    cli_validation,
    cli_vibration,
    cli_warehouse,
    cli_warranty,
    cli_warranty_analytics,
    cli_wax_room,
    cli_weld,
    cli_win_loss,
)
from meltmark.cli_common import Handler
from meltmark.config import Config
from meltmark.errors import MeltmarkError
from meltmark.observability import (
    LOG_LEVELS,
    capture_unexpected,
    configure_error_tracking,
    configure_logging,
    get_logger,
)
from meltmark.render import render
from meltmark.store import Store

# Command groups in the order their help sections should appear.
_GROUPS = (
    cli_system,
    cli_reference,
    cli_scheduling,
    cli_commercial,
    cli_purchasing,
    cli_orders,
    cli_materials,
    cli_molding,
    cli_sand,
    cli_lab,
    cli_pouring,
    cli_lots,
    cli_fulfilment,
    cli_packaging,
    cli_fmea,
    cli_billing,
    cli_treatment,
    cli_inspection,
    cli_energy,
    cli_maintenance,
    cli_crew,
    cli_safety,
    cli_rma,
    cli_pattern,
    cli_core_shop,
    cli_campaigns,
    cli_spc,
    cli_counts,
    cli_costs,
    cli_engineering,
    cli_warehouse,
    cli_calibration,
    cli_supplier_quality,
    cli_training,
    cli_documents,
    cli_environment,
    cli_recall,
    cli_quality,
    cli_internal_audit,
    cli_msa,
    cli_ndt,
    cli_mechanical,
    cli_microstructure,
    cli_gating,
    cli_thermal,
    cli_declarations,
    cli_lifting,
    cli_vibration,
    cli_oil,
    cli_kaizen,
    cli_five_s,
    cli_silica,
    cli_noise,
    cli_heat_stress,
    cli_respirator,
    cli_loto,
    cli_hot_work,
    cli_dust,
    cli_forklift,
    cli_ppap,
    cli_complaints,
    cli_lpa,
    cli_apqp,
    cli_quality_costs,
    cli_energy_mgmt,
    cli_supplier_dev,
    cli_planning,
    cli_capacity,
    cli_scorecards,
    cli_warranty,
    cli_containment,
    cli_oee,
    cli_heat_treatment,
    cli_refractory,
    cli_validation,
    cli_handover,
    cli_carbon,
    cli_agreements,
    cli_pareto,
    cli_uncertainty,
    cli_lines,
    cli_characteristics,
    cli_requirements,
    cli_first_article,
    cli_eight_d,
    cli_claims,
    cli_deviations,
    cli_switching,
    cli_trials,
    cli_melt,
    cli_weld,
    cli_audit,
    cli_sequence,
    cli_charge,
    cli_cooling,
    cli_air,
    cli_burners,
    cli_quench,
    cli_blast,
    cli_coils,
    cli_coating,
    cli_reclaim,
    cli_core_store,
    cli_fettling,
    cli_shakeout,
    cli_dispatch,
    cli_pattern_racks,
    cli_simulation,
    cli_plant,
    cli_customer,
    cli_shooter,
    cli_surveillance,
    cli_tool_crib,
    cli_wax_room,
    cli_die_casting,
    cli_grinding,
    cli_passes,
    cli_climate,
    cli_bricks,
    cli_booths,
    cli_pipeline,
    cli_extinguishers,
    cli_steam_traps,
    cli_pressure_vessels,
    cli_demand,
    cli_reliability,
    cli_load,
    cli_lead_time,
    cli_thermography,
    cli_blades,
    cli_drift,
    cli_transit,
    cli_win_loss,
    cli_flasks,
    cli_backlog,
    cli_spend,
    cli_skills_gap,
    cli_filters,
    cli_ppe,
    cli_complaint_analytics,
    cli_return_analytics,
    cli_slings,
    cli_tips,
    cli_adjustment_analytics,
    cli_warranty_analytics,
    cli_rods,
    cli_training_analytics,
    cli_receipt_analytics,
    cli_payment_analytics,
    cli_credit_analytics,
    cli_audit_analytics,
    cli_scrap_analytics,
    cli_charge_analytics,
    cli_invoice_analytics,
    cli_shipment_analytics,
)
_HANDLERS: dict[str, Handler] = {}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="meltmark",
        description="Metal casting foundry operations: alloys, patterns, furnaces, "
        "heats, and casting orders.",
    )
    parser.add_argument(
        "--db",
        default=os.environ.get("MELTMARK_DB", "meltmark.db"),
        help="database path (default $MELTMARK_DB or meltmark.db)",
    )
    parser.add_argument(
        "--actor",
        default=os.environ.get("MELTMARK_ACTOR"),
        help="who is making the change; required for mutations (default $MELTMARK_ACTOR)",
    )
    parser.add_argument("--json", action="store_true", help="emit JSON instead of text")
    parser.add_argument(
        "--log-level",
        choices=LOG_LEVELS,
        default=os.environ.get("MELTMARK_LOG_LEVEL", "WARNING").upper(),
        help="structured JSON log level on stderr (default $MELTMARK_LOG_LEVEL or WARNING)",
    )
    parser.add_argument("--version", action="version", version=f"meltmark {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)
    for module in _GROUPS:
        _HANDLERS.update(_register_module(module, sub))
    return parser


def _register_module(
    module: ModuleType,
    sub: argparse._SubParsersAction[argparse.ArgumentParser],
) -> dict[str, Handler]:
    """Register one command module: declarative modules expose their
    Group as ``group``; table-driven modules expose a ``register``
    function built by cli_common.group_register."""
    register = getattr(module, "register", None)
    if register is None:
        register = cast(Any, module).group.register
    return cast(dict[str, Handler], register(sub))


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    config = Config(
        db_path=Path(args.db),
        actor=args.actor,
        json_output=args.json,
        log_level=args.log_level,
        sentry_dsn=os.environ.get("MELTMARK_SENTRY_DSN") or None,
    )
    configure_logging(config.log_level)
    configure_error_tracking(config.sentry_dsn)
    log = get_logger()
    started = time.monotonic()
    log.info("command_started", command=args.command, actor=config.actor)
    try:
        if args.command == "restore":
            # Restore creates the destination; opening the store first would
            # create an empty database there and make restore refuse.
            payload, exit_code = backup.restore(Path(args.path), config.db_path), 0
        else:
            store = Store(config.db_path)
            try:
                payload, exit_code = _HANDLERS[args.command](store, config, args)
            finally:
                store.close()
    except MeltmarkError as exc:
        log.warning(
            "command_failed",
            command=args.command,
            error_code=exc.code,
            exit_code=exc.exit_code,
            duration_ms=round((time.monotonic() - started) * 1000),
        )
        error = {"error": exc.message, "code": exc.code}
        print(render(error, config.json_output), file=sys.stderr)
        return exc.exit_code
    except Exception as exc:
        # A bug, not a domain answer: report it if the operator opted
        # into error tracking, then let the traceback stand.
        capture_unexpected(exc)
        raise
    log.info(
        "command_completed",
        command=args.command,
        exit_code=exit_code,
        duration_ms=round((time.monotonic() - started) * 1000),
    )
    print(render(payload, config.json_output))
    return exit_code

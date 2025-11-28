"""Fire extinguishers: a unit is only protection if it is
charged, sealed and in date.

Monthly visual checks weigh the unit against its nominal
charge and confirm pressure and pin seal. Annual service and
the five-year pressure test run on their own clocks from the
last service of that kind, or from manufacture when none is
recorded. A discharged or failed unit is named in the report
until it is serviced back into use."""

from typing import Any

from meltmark import entities, specs, transitions
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Rows, Store
from meltmark.units import as_of_date, clean_code, clean_text, date_or_today, due_after

CHECK_INTERVAL_DAYS = 31
ANNUAL_INTERVAL_DAYS = 365
PRESSURE_TEST_INTERVAL_DAYS = 1826


def create_extinguisher(
    store: Store,
    actor: str | None,
    code: str,
    location: str,
    kind: str,
    nominal_weight_g: int,
    manufactured_on: str | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """Register one extinguisher at its wall location."""
    cleaned = clean_code(code, "extinguisher code")
    checked_kind = specs.check_member(kind, specs.EXTINGUISHER_KINDS, "extinguisher kind")
    if nominal_weight_g <= 0:
        raise ValidationError("nominal weight must be positive")
    store.insert_audited(
        actor,
        "extinguisher",
        cleaned,
        f"location={location.strip()} kind={checked_kind}",
        "extinguishers",
        {
            "code": cleaned,
            "location": clean_text(location, "location"),
            "kind": checked_kind,
            "nominal_weight_g": nominal_weight_g,
            "manufactured_on": date_or_today(manufactured_on, "manufactured date"),
            "status": "in_service",
            "notes": notes.strip(),
        },
        "extinguisher",
    )
    return get_extinguisher(store, cleaned)


def weight_loss_bp(nominal_g: int, weight_g: int) -> int:
    """Charge loss in basis points; negative means overfilled."""
    return (nominal_g - weight_g) * 10_000 // nominal_g


def check_verdict(nominal_g: int, weight_g: int, pressure_ok: bool, pin_sealed: bool) -> str:
    """Fail on lost pressure, broken seal or a tenth of the
    charge gone; watch from a twentieth lost."""
    loss = weight_loss_bp(nominal_g, weight_g)
    if not pressure_ok or not pin_sealed or loss > 1000:
        return "fail"
    if loss > 500:
        return "watch"
    return "pass"


def _last_service(services: Rows, kind: str) -> str | None:
    days = [str(s["serviced_on"]) for s in services if s["service_kind"] == kind]
    return max(days) if days else None


def _decorate(store: Store, rows: Rows) -> Rows:
    store.attach_children(
        rows, "extinguisher_checks", "extinguisher_id", "checks", "checked_on, code"
    )
    store.attach_children(
        rows, "extinguisher_services", "extinguisher_id", "services", "serviced_on, code"
    )
    for row in rows:
        entities.summarise_children(
            row,
            "checks",
            count_as="checks_count",
            latest_fields={"latest_verdict": "verdict", "latest_weight_g": "weight_g"},
            last_on=("last_checked_on", "checked_on"),
        )
        entities.summarise_children(
            row,
            "services",
            count_as="services_count",
            sum_fields={"service_cost_cents": "cost_cents"},
        )
        nominal = int(row["nominal_weight_g"])
        latest_weight = row["latest_weight_g"]
        row["weight_loss_bp"] = (
            weight_loss_bp(nominal, int(latest_weight)) if latest_weight is not None else None
        )
        made = str(row["manufactured_on"])
        last_check = row["last_checked_on"]
        row["check_due_on"] = due_after(str(last_check or made), CHECK_INTERVAL_DAYS)
        annual = _last_service(row["services"], "annual") or made
        row["annual_due_on"] = due_after(annual, ANNUAL_INTERVAL_DAYS)
        tested = _last_service(row["services"], "pressure_test") or made
        row["pressure_test_due_on"] = due_after(tested, PRESSURE_TEST_INTERVAL_DAYS)
    return rows


get_extinguisher = entities.code_getter("extinguishers", "extinguisher", _decorate)
list_extinguishers = entities.status_lister(
    "extinguishers", specs.EXTINGUISHER_STATUSES, _decorate, order_by="location, code"
)

# In service, discharged, maintenance, retired; retired is final.
set_extinguisher_status = transitions.status_setter(
    "extinguisher", "extinguishers", "extinguisher", get_extinguisher,
    specs.EXTINGUISHER_STATUSES, final=("retired",),
    final_suffix="; status is final", action="extinguisher_status",
    allow_noop=True, detail_arrow=True,
)  # fmt: skip


def record_check(
    store: Store,
    actor: str | None,
    code: str,
    extinguisher_code: str,
    weight_g: int,
    pressure_ok: bool = True,
    pin_sealed: bool = True,
    checked_on: str | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """Record one monthly visual check with its verdict."""
    if weight_g <= 0:
        raise ValidationError("checked weight must be positive")
    unit = get_extinguisher(store, extinguisher_code)
    if unit["status"] == "retired":
        raise ConflictError(f"extinguisher {unit['code']} is retired")
    verdict = check_verdict(int(unit["nominal_weight_g"]), weight_g, pressure_ok, pin_sealed)
    store.insert_audited(
        actor,
        "extinguisher_check",
        clean_code(code, "check code"),
        f"extinguisher={unit['code']} verdict={verdict}",
        "extinguisher_checks",
        {
            "code": clean_code(code, "check code"),
            "extinguisher_id": unit["id"],
            "weight_g": weight_g,
            "pressure_ok": int(pressure_ok),
            "pin_sealed": int(pin_sealed),
            "verdict": verdict,
            "checked_on": date_or_today(checked_on, "checked date"),
            "notes": notes.strip(),
        },
        "extinguisher check",
    )
    return get_extinguisher(store, str(unit["code"]))


def record_service(
    store: Store,
    actor: str | None,
    code: str,
    extinguisher_code: str,
    service_kind: str,
    cost_cents: int = 0,
    serviced_on: str | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """Record annual service, pressure test, refill or repair.
    A refill returns a discharged unit to service."""
    checked_kind = specs.check_member(service_kind, specs.EXTINGUISHER_SERVICES, "service kind")
    if cost_cents < 0:
        raise ValidationError("service cost must not be negative")
    unit = get_extinguisher(store, extinguisher_code)
    if unit["status"] == "retired":
        raise ConflictError(f"extinguisher {unit['code']} is retired")
    store.insert_audited(
        actor,
        "extinguisher_service",
        clean_code(code, "service code"),
        f"extinguisher={unit['code']} kind={checked_kind} cost_cents={cost_cents}",
        "extinguisher_services",
        {
            "code": clean_code(code, "service code"),
            "extinguisher_id": unit["id"],
            "service_kind": checked_kind,
            "cost_cents": cost_cents,
            "serviced_on": date_or_today(serviced_on, "serviced date"),
            "notes": notes.strip(),
        },
        "extinguisher service",
    )
    if checked_kind == "refill" and unit["status"] == "discharged":
        set_extinguisher_status(store, actor, str(unit["code"]), "in_service")
    return get_extinguisher(store, str(unit["code"]))


def report(store: Store, as_of: str | None = None) -> dict[str, Any]:
    """Overdue clocks, failed checks and coverage by location."""
    day = as_of_date(as_of)
    units = [u for u in list_extinguishers(store) if u["status"] != "retired"]

    def overdue(field: str) -> list[str]:
        return [u["code"] for u in units if str(u[field]) < day.isoformat()]

    locations: dict[str, int] = {}
    for unit in units:
        locations[str(unit["location"])] = locations.get(str(unit["location"]), 0) + 1
    return {
        "as_of": day.isoformat(),
        "units": len(units),
        "in_service": sum(1 for u in units if u["status"] == "in_service"),
        "discharged": [u["code"] for u in units if u["status"] == "discharged"],
        "failed_checks": [u["code"] for u in units if u["latest_verdict"] == "fail"],
        "watch_checks": [u["code"] for u in units if u["latest_verdict"] == "watch"],
        "never_checked": [u["code"] for u in units if u["last_checked_on"] is None],
        "check_overdue": overdue("check_due_on"),
        "annual_overdue": overdue("annual_due_on"),
        "pressure_test_overdue": overdue("pressure_test_due_on"),
        "service_cost_cents": sum(int(u["service_cost_cents"]) for u in units),
        "by_location": [
            {"location": name, "units": count} for name, count in sorted(locations.items())
        ],
    }

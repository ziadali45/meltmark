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
from meltmark.errors import ValidationError
from meltmark.store import Rows, Store
from meltmark.units import clean_code, clean_text, date_or_today, due_after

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

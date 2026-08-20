"""Exact quantity parsing. Money is USD integer cents, mass integer grams,
chemistry percentages integer basis points (1 bp = 0.01%). Decimal parsing
refuses anything that would need rounding: fractional cents are an error,
never silently rounded."""

from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from typing import Any

from meltmark import specs
from meltmark.errors import ValidationError


def _decimal(text: str, what: str) -> Decimal:
    try:
        value = Decimal(text.strip())
    except (InvalidOperation, AttributeError) as exc:
        raise ValidationError(f"{what} is not a number: {text!r}") from exc
    if not value.is_finite():
        raise ValidationError(f"{what} must be finite: {text!r}")
    return value


def parse_cents(text: str) -> int:
    """Parse a USD amount like '12.34' into integer cents, refusing fractions of a cent."""
    cents = _decimal(text, "amount") * 100
    if cents != cents.to_integral_value():
        raise ValidationError(f"amount has a fraction of a cent: {text!r}")
    return int(cents)


def format_cents(cents: int) -> str:
    sign = "-" if cents < 0 else ""
    whole, frac = divmod(abs(cents), 100)
    return f"{sign}{whole}.{frac:02d}"


def parse_grams(text: str) -> int:
    """Parse kilograms like '1250.5' into integer grams, refusing sub-gram precision."""
    grams = _decimal(text, "mass (kg)") * 1000
    if grams != grams.to_integral_value():
        raise ValidationError(f"mass has sub-gram precision: {text!r}")
    return int(grams)


def format_kg(grams: int) -> str:
    sign = "-" if grams < 0 else ""
    whole, frac = divmod(abs(grams), 1000)
    return f"{sign}{whole}.{frac:03d}"


def parse_bp(text: str) -> int:
    """Parse a percentage like '3.25' into basis points, refusing finer precision."""
    bp = _decimal(text, "percentage") * 100
    if bp != bp.to_integral_value():
        raise ValidationError(f"percentage is finer than 0.01%: {text!r}")
    return int(bp)


def format_bp(bp: int) -> str:
    sign = "-" if bp < 0 else ""
    whole, frac = divmod(abs(bp), 100)
    return f"{sign}{whole}.{frac:02d}"


def parse_micrometres(text: str) -> int:
    """Parse millimetres like '50.10' into integer micrometres, refusing
    sub-micrometre precision."""
    micrometres = _decimal(text, "length (mm)") * 1000
    if micrometres != micrometres.to_integral_value():
        raise ValidationError(f"length has sub-micrometre precision: {text!r}")
    return int(micrometres)


def parse_kwh(text: str) -> int:
    """Parse kilowatt-hours like '1250.375' into integer milli-kWh (watt-hours),
    refusing finer precision so energy arithmetic stays exact."""
    milli = _decimal(text, "energy (kWh)") * 1000
    if milli != milli.to_integral_value():
        raise ValidationError(f"energy is finer than 0.001 kWh: {text!r}")
    return int(milli)


def format_kwh(milli_kwh: int) -> str:
    sign = "-" if milli_kwh < 0 else ""
    whole, frac = divmod(abs(milli_kwh), 1000)
    return f"{sign}{whole}.{frac:03d}"


def parse_deci_kpa(text: str) -> int:
    """Parse green strength in kPa like '115.0' into deci-kPa, refusing
    finer precision so sand test values stay exact integers."""
    deci = _decimal(text, "green strength (kPa)") * 10
    if deci != deci.to_integral_value():
        raise ValidationError(f"green strength is finer than 0.1 kPa: {text!r}")
    return int(deci)


def parse_tenths(text: str, what: str) -> int:
    """Parse a decimal like '1250.5' into integer tenths, refusing finer
    precision so electrical and thickness readings stay exact."""
    tenths = _decimal(text, what) * 10
    if tenths != tenths.to_integral_value():
        raise ValidationError(f"{what} is finer than 0.1: {text!r}")
    return int(tenths)


def parse_milli(text: str, what: str) -> int:
    """Parse a decimal like '3400.125' into integer milli-units, refusing
    finer precision so SPC values stay exact."""
    milli = _decimal(text, what) * 1000
    if milli != milli.to_integral_value():
        raise ValidationError(f"{what} is finer than 0.001: {text!r}")
    return int(milli)


def require_positive(value: int, what: str) -> int:
    if value <= 0:
        raise ValidationError(f"{what} must be positive, got {value}")
    return value


def require_non_negative(value: int, what: str) -> int:
    if value < 0:
        raise ValidationError(f"{what} must not be negative, got {value}")
    return value


def clean_code(text: str, what: str = "code") -> str:
    code = text.strip().upper()
    if not code:
        raise ValidationError(f"{what} must not be blank")
    if any(ch.isspace() for ch in code):
        raise ValidationError(f"{what} must not contain whitespace: {text!r}")
    if len(code) > 64:
        raise ValidationError(f"{what} is too long (max 64 characters)")
    return code


def code_filter(clause: str, value: str | None, what: str) -> tuple[str, str | None]:
    """One optional list filter on a business-code column."""
    return clause, clean_code(value, what) if value else None


def order_heat_filters(
    alias: str,
    status: str | None,
    statuses: tuple[str, ...],
    order_code: str | None,
    heat_code: str | None,
) -> list[tuple[str, str | None]]:
    """The status/order/heat filter triple lot and mold listings share:
    validated status on the aliased table, business codes for the
    joined order and heat."""
    return [
        specs.member_filter(f"{alias}.status = ?", status, statuses, "status"),
        code_filter("o.code = ?", order_code, "order code"),
        code_filter("h.code = ?", heat_code, "heat code"),
    ]


def clean_text(text: str, what: str) -> str:
    cleaned = text.strip()
    if not cleaned:
        raise ValidationError(f"{what} must not be blank")
    return cleaned


def clean_part_number(part_number: str) -> str:
    """A part number as recorded on orders and quality records:
    trimmed, never blank, case preserved as the customer writes it."""
    return clean_text(part_number, "part number")


def clean_actor(actor: str | None) -> str:
    if actor is None or not actor.strip():
        raise ValidationError("an actor is required for every mutation (--actor)")
    return actor.strip()


def lining_remaining(lining_heats: int, lining_limit: int | None) -> int | None:
    """Heats left on a refractory lining, or None when no limit is tracked.
    Shared by furnaces and ladles so the arithmetic has one home."""
    return lining_limit - lining_heats if lining_limit is not None else None


def decorate_lining(row: dict[str, Any]) -> dict[str, Any]:
    row["lining_remaining"] = lining_remaining(row["lining_heats"], row["lining_limit"])
    return row


def parse_moment(text: str, what: str) -> datetime:
    """Parse an ISO timestamp that must carry a timezone offset, so ordering
    comparisons between recorded times are never ambiguous."""
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError as exc:
        raise ValidationError(f"{what} must be an ISO timestamp, got {text!r}") from exc
    if parsed.tzinfo is None:
        raise ValidationError(f"{what} must carry a timezone offset, got {text!r}")
    return parsed


def clean_period(period: str) -> str:
    """Validate a YYYY-MM reporting period."""
    cleaned = period.strip()
    parts = cleaned.split("-")
    if len(parts) != 2 or len(parts[0]) != 4 or len(parts[1]) != 2:
        raise ValidationError(f"period must be YYYY-MM, got {period!r}")
    try:
        year, month = int(parts[0]), int(parts[1])
    except ValueError as exc:
        raise ValidationError(f"period must be YYYY-MM, got {period!r}") from exc
    if not 1 <= month <= 12 or year < 1:
        raise ValidationError(f"period must be YYYY-MM, got {period!r}")
    return cleaned


def parse_date(text: str, what: str) -> date:
    """Parse a YYYY-MM-DD calendar date, refusing timestamps and free text."""
    try:
        parsed = date.fromisoformat(text.strip())
    except (ValueError, AttributeError) as exc:
        raise ValidationError(f"{what} must be YYYY-MM-DD, got {text!r}") from exc
    if parsed.isoformat() != text.strip():
        raise ValidationError(f"{what} must be YYYY-MM-DD, got {text!r}")
    return parsed


def as_of_date(as_of: str | None) -> date:
    """The report date: an explicit YYYY-MM-DD, else today."""
    return parse_date(as_of, "as of") if as_of else date.today()


def date_or_today(text: str | None, what: str) -> str:
    """An explicit YYYY-MM-DD date as ISO text, else today: the default
    every dated record shares when the operator omits the date."""
    return parse_date(text, what).isoformat() if text else as_of_date(None).isoformat()


def due_after(day_text: str, interval_days: int) -> str:
    """The next due date one interval after a recorded day, as ISO
    text: the shared arithmetic behind every test-interval due
    date."""
    return (date.fromisoformat(day_text) + timedelta(days=interval_days)).isoformat()


def decorate_interval_tests(
    rows: list[dict[str, Any]], *, include_latest_on: bool = False
) -> list[dict[str, Any]]:
    """Derived test state for interval-tested equipment: count,
    latest verdict and the next due date one recorded interval
    after the latest test. Rows carry their tests under "tests"
    in tested order; equipment-specific derivations stay local."""
    for row in rows:
        tests = row["tests"]
        latest = tests[-1] if tests else None
        row["test_count"] = len(tests)
        row["latest_verdict"] = latest["verdict"] if latest else None
        if include_latest_on:
            row["latest_tested_on"] = latest["tested_on"] if latest else None
        row["next_test_due_on"] = (
            due_after(str(latest["tested_on"]), int(row["test_interval_days"])) if latest else None
        )
    return rows


def overdue_entry(code: str, due_on: str | None, day: date) -> dict[str, Any]:
    """One overdue-report row: the record, its due date and whole
    days overdue, with never-tested records carrying no count."""
    return {
        "code": code,
        "next_test_due_on": due_on,
        "days_overdue": (day - date.fromisoformat(due_on)).days if due_on else None,
    }


def split_largest_remainder(total: int, weights: list[int]) -> list[int]:
    """Split ``total`` across ``weights`` so the parts sum exactly to it.

    Each part starts at its floored share; the leftover units go one each
    to the largest fractional remainders, ties broken by position so the
    result is deterministic. This is the one home for the allocation
    arithmetic money, mass and energy splits all need."""
    if total < 0:
        raise ValidationError(f"cannot split a negative total: {total}")
    if not weights or any(weight < 0 for weight in weights) or sum(weights) <= 0:
        raise ValidationError("split weights must be non-negative with a positive sum")
    weight_sum = sum(weights)
    parts = [total * weight // weight_sum for weight in weights]
    leftover = total - sum(parts)
    ranked = sorted(range(len(weights)), key=lambda i: (-(total * weights[i] % weight_sum), i))
    for index in ranked[:leftover]:
        parts[index] += 1
    return parts


def bp_amount(amount_cents: int, bp: int) -> int:
    """``bp`` basis points of an amount, rounded half up to whole cents.

    The one documented rounding rule for tax and overhead: a fraction of
    exactly half a cent rounds up, never to even and never down."""
    if bp < 0:
        raise ValidationError(f"basis points must not be negative, got {bp}")
    return (amount_cents * bp + 5_000) // 10_000


def like_pattern(term: str) -> str:
    """Escape LIKE wildcards so a search term matches literally."""
    escaped = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def grouped_rows(rows: list[dict[str, Any]], field: str) -> dict[str, list[dict[str, Any]]]:
    """Rows grouped by one text field, first-seen order kept:
    the grouping every analytics profile starts from."""
    grouped: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        grouped.setdefault(str(row[field]), []).append(row)
    return grouped


def sorted_unique(rows: list[dict[str, Any]], field: str) -> list[str]:
    """The distinct text values of one field across rows, sorted."""
    return sorted({str(row[field]) for row in rows})


def total_int(rows: list[dict[str, Any]], field: str) -> int:
    """Sum of one integer field across rows."""
    return sum(int(row[field]) for row in rows)

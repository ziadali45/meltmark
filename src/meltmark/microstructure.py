"""Microstructure examination: polished samples rated field by field
for graphite form, size and nodularity, with ferrite and pearlite
matrix fractions in basis points.

Rating a sample averages its fields exactly and judges the averages
against the targets recorded when the sample was prepared: mean
nodularity at or above target and mean ferrite inside its window.
The verdict is derived, never typed, and a sample with no fields
cannot be rated."""

from typing import Any

from meltmark import specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Rows, Store, utc_now
from meltmark.units import clean_code, date_or_today

_SELECT = (
    "SELECT s.*, h.code AS heat_code FROM micro_samples s LEFT JOIN heats h ON h.id = s.heat_id"
)


def _bp(value: int, label: str) -> int:
    if not 0 <= value <= 10_000:
        raise ValidationError(f"{label} must be 0..10000 bp, got {value}")
    return value


def create_sample(
    store: Store,
    actor: str | None,
    code: str,
    prepared_on: str | None = None,
    heat_code: str | None = None,
    part_number: str = "",
    alloy_code: str = "",
    location: str = "",
    etchant: str = "nital",
    target_nodularity_bp: int = 0,
    ferrite_min_bp: int = 0,
    ferrite_max_bp: int = 10_000,
    notes: str = "",
) -> dict[str, Any]:
    """Prepare a sample with the targets its rating will be judged by."""
    cleaned = clean_code(code, "sample code")
    if not heat_code and not part_number.strip():
        raise ValidationError("a microstructure sample needs a heat or a part number")
    chosen_etchant = specs.check_member(etchant, specs.ETCHANTS, "etchant")
    _bp(target_nodularity_bp, "target nodularity")
    _bp(ferrite_min_bp, "ferrite minimum")
    _bp(ferrite_max_bp, "ferrite maximum")
    if ferrite_min_bp > ferrite_max_bp:
        raise ValidationError("ferrite minimum is above the ferrite maximum")
    day = date_or_today(prepared_on, "prepared on")
    with store.audited(actor, "create", "micro_sample", cleaned) as entry:
        heat_id = store.resolve_code("heats", heat_code, "heat") if heat_code else None
        entry.detail = f"heat={heat_code or '-'} part={part_number.strip() or '-'}"
        store.insert_unique(
            "INSERT INTO micro_samples (code, heat_id, part_number, alloy_code, "
            "location, etchant, prepared_on, target_nodularity_bp, ferrite_min_bp, "
            "ferrite_max_bp, notes, actor, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                cleaned,
                heat_id,
                part_number.strip(),
                alloy_code.strip(),
                location.strip(),
                chosen_etchant,
                day,
                target_nodularity_bp,
                ferrite_min_bp,
                ferrite_max_bp,
                notes.strip(),
                entry.actor,
                utc_now(),
            ),
            "micro sample",
            cleaned,
        )
    return get_sample(store, cleaned)


def _decorate(store: Store, rows: Rows) -> Rows:
    store.attach_children(rows, "micro_fields", "sample_id", "fields", "code")
    for row in rows:
        fields = row["fields"]
        row["field_count"] = len(fields)
        if fields:
            row["avg_nodularity_bp"] = sum(int(f["nodularity_bp"]) for f in fields) // len(fields)
            row["avg_ferrite_bp"] = sum(int(f["ferrite_bp"]) for f in fields) // len(fields)
            row["avg_pearlite_bp"] = sum(int(f["pearlite_bp"]) for f in fields) // len(fields)
        else:
            row["avg_nodularity_bp"] = None
            row["avg_ferrite_bp"] = None
            row["avg_pearlite_bp"] = None
    return rows


def get_sample(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(_SELECT + " WHERE s.code = ?", code, "micro sample", "sample code")
    return _decorate(store, [row])[0]


def list_samples(store: Store, heat_code: str | None = None, status: str | None = None) -> Rows:
    rows = store.filtered(
        _SELECT,
        [
            ("h.code = ?", heat_code.strip() if heat_code else None),
            specs.member_filter("s.status = ?", status, specs.MICRO_SAMPLE_STATUSES, "status"),
        ],
        "s.prepared_on DESC, s.code",
    )
    return _decorate(store, rows)


def record_field(
    store: Store,
    actor: str | None,
    code: str,
    sample_code: str,
    magnification: int,
    graphite_form: str,
    graphite_size: int,
    nodularity_bp: int,
    ferrite_bp: int,
    pearlite_bp: int,
) -> dict[str, Any]:
    """Rate one microscope field on an open sample. Matrix fractions
    must not claim more than the whole field between them."""
    cleaned = clean_code(code, "field code")
    form = specs.check_member(graphite_form, specs.GRAPHITE_FORMS, "graphite form")
    if magnification < 1:
        raise ValidationError(f"magnification must be at least 1, got {magnification}")
    if not 1 <= graphite_size <= 8:
        raise ValidationError(f"graphite size must be 1..8, got {graphite_size}")
    _bp(nodularity_bp, "nodularity")
    _bp(ferrite_bp, "ferrite")
    _bp(pearlite_bp, "pearlite")
    if ferrite_bp + pearlite_bp > 10_000:
        raise ValidationError(
            f"ferrite {ferrite_bp} bp plus pearlite {pearlite_bp} bp exceeds the field"
        )
    with store.audited(actor, "record_field", "micro_sample", sample_code) as entry:
        sample = get_sample(store, sample_code)
        entry.code = sample["code"]
        if sample["status"] != "open":
            raise ConflictError(
                f"sample {sample['code']} is {sample['status']}; "
                "fields are recorded while it is open"
            )
        entry.detail = f"form={form} nodularity_bp={nodularity_bp}"
        store.insert_unique(
            "INSERT INTO micro_fields (code, sample_id, magnification, graphite_form, "
            "graphite_size, nodularity_bp, ferrite_bp, pearlite_bp, actor, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                cleaned,
                sample["id"],
                magnification,
                form,
                graphite_size,
                nodularity_bp,
                ferrite_bp,
                pearlite_bp,
                entry.actor,
                utc_now(),
            ),
            "micro field",
            cleaned,
        )
    return get_sample(store, sample_code)


def rate_sample(
    store: Store, actor: str | None, code: str, rated_on: str | None = None
) -> dict[str, Any]:
    """Close an open sample, deriving the verdict from field averages
    against the recorded targets."""
    day = date_or_today(rated_on, "rated on")
    with store.audited(actor, "rate", "micro_sample", code) as entry:
        sample = get_sample(store, code)
        entry.code = sample["code"]
        if sample["status"] != "open":
            raise ConflictError(
                f"sample {sample['code']} is {sample['status']}; only an open sample rates"
            )
        if not sample["fields"]:
            raise ConflictError(f"sample {sample['code']} has no fields to rate")
        if day < str(sample["prepared_on"]):
            raise ValidationError(f"rated on {day} is before prepared on {sample['prepared_on']}")
        nodularity_ok = int(sample["avg_nodularity_bp"]) >= int(sample["target_nodularity_bp"])
        ferrite_ok = (
            int(sample["ferrite_min_bp"])
            <= int(sample["avg_ferrite_bp"])
            <= int(sample["ferrite_max_bp"])
        )
        verdict = "pass" if nodularity_ok and ferrite_ok else "fail"
        entry.detail = (
            f"verdict={verdict} nodularity_bp={sample['avg_nodularity_bp']} "
            f"ferrite_bp={sample['avg_ferrite_bp']}"
        )
        store.conn.execute(
            "UPDATE micro_samples SET status = 'rated', verdict = ?, rated_on = ? WHERE id = ?",
            (verdict, day, sample["id"]),
        )
    return get_sample(store, code)


def microstructure_report(store: Store) -> dict[str, Any]:
    """Rated samples by verdict and average nodularity by alloy,
    counted from recorded fields only."""
    totals = store.aggregate(
        "SELECT COUNT(*) AS samples, SUM(status = 'open') AS open_count, "
        "SUM(status = 'rated') AS rated, SUM(verdict = 'fail') AS failed "
        "FROM micro_samples"
    )
    rated = int(totals["rated"] or 0)
    failed = int(totals["failed"] or 0)
    by_alloy = store.rows(
        "SELECT s.alloy_code, COUNT(f.id) AS fields, "
        "CAST(AVG(f.nodularity_bp) AS INTEGER) AS avg_nodularity_bp, "
        "CAST(AVG(f.ferrite_bp) AS INTEGER) AS avg_ferrite_bp "
        "FROM micro_samples s JOIN micro_fields f ON f.sample_id = s.id "
        "WHERE s.alloy_code != '' GROUP BY s.alloy_code ORDER BY s.alloy_code"
    )
    return {
        "samples": int(totals["samples"]),
        "open": int(totals["open_count"] or 0),
        "rated": rated,
        "failed": failed,
        "pass_rate_bp": (rated - failed) * 10_000 // rated if rated else 0,
        "by_alloy": by_alloy,
    }

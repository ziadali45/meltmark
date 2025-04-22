"""Shot blast and surface preparation.

Each machine records its media and the surface-profile window it
must hold. A blast run records part, quantity, minutes, achieved
cleanliness grade and measured profile; the verdict derives from
the profile window, and media consumption per blasted tonne
derives from top-ups against run mass, so media breakdown shows
as rising consumption rather than opinion."""

from typing import Any

from meltmark import specs
from meltmark.errors import ValidationError
from meltmark.store import Rows, Store
from meltmark.units import clean_code, clean_text, require_positive


def register_machine(
    store: Store,
    actor: str | None,
    code: str,
    name: str,
    kind: str,
    media_kind: str,
    media_size_milli_mm: int,
    wheel_kw_milli: int = 0,
    profile_min_milli_mm: int = 0,
    profile_max_milli_mm: int = 0,
    notes: str = "",
) -> dict[str, Any]:
    """Register one blast machine with its media and profile window."""
    cleaned = clean_code(code, "blast machine code")
    chosen = specs.check_member(kind, specs.BLAST_MACHINE_KINDS, "blast machine kind")
    media = specs.check_member(media_kind, specs.MEDIA_KINDS, "media kind")
    require_positive(media_size_milli_mm, "media size milli-mm")
    if wheel_kw_milli < 0:
        raise ValidationError("wheel power must not be negative")
    if profile_min_milli_mm < 0 or profile_max_milli_mm < profile_min_milli_mm:
        raise ValidationError(
            f"profile window must satisfy 0 <= min <= max, "
            f"got {profile_min_milli_mm}..{profile_max_milli_mm}"
        )
    store.insert_audited(
        actor,
        "blast_machine",
        cleaned,
        f"kind={chosen} media={media}",
        "blast_machines",
        {
            "code": cleaned,
            "name": clean_text(name, "machine name"),
            "kind": chosen,
            "status": "standby",
            "media_kind": media,
            "media_size_milli_mm": media_size_milli_mm,
            "wheel_kw_milli": wheel_kw_milli,
            "profile_min_milli_mm": profile_min_milli_mm,
            "profile_max_milli_mm": profile_max_milli_mm,
            "notes": notes.strip(),
        },
        "blast machine",
    )
    return machine(store, cleaned)


def _with_runs(store: Store, rows: Rows) -> Rows:
    store.attach_children(rows, "blast_runs", "machine_id", "runs", "run_on, code")
    store.attach_children(rows, "media_topups", "machine_id", "topups", "topped_on, code")
    for row in rows:
        runs = row["runs"]
        row["run_count"] = len(runs)
        row["blasted_quantity"] = sum(int(run["quantity"]) for run in runs)
        row["blast_minutes"] = sum(int(run["minutes"]) for run in runs)
        row["failed_runs"] = [run for run in runs if run["verdict"] == "fail"]
        row["media_topup_kg"] = sum(int(topup["kg"]) for topup in row["topups"])
        row["media_cost_cents"] = sum(int(topup["cost_cents"]) for topup in row["topups"])
    return rows


def machine(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(
        "SELECT * FROM blast_machines WHERE code = ?",
        code,
        "blast machine",
        "blast machine code",
    )
    return _with_runs(store, [row])[0]


def machines(store: Store, kind: str | None = None, status: str | None = None) -> Rows:
    rows = store.filtered(
        "SELECT * FROM blast_machines",
        [
            specs.member_filter("kind = ?", kind, specs.BLAST_MACHINE_KINDS, "kind"),
            specs.member_filter("status = ?", status, specs.BLAST_MACHINE_STATUSES, "status"),
        ],
        "code",
    )
    return _with_runs(store, rows)

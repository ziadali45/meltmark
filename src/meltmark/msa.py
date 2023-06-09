"""Measurement system analysis: gage repeatability and reproducibility
studies. Operators measure the same parts repeatedly; readings are
integer milli-units of the characteristic's unit.

The study computes equipment variation from within-operator ranges,
appraiser variation from operator means, and %GRR against the stated
tolerance: under 10% acceptable, 10-30% conditional, over 30%
unacceptable. Distinct categories (ndc) come from part variation."""

from typing import Any

from meltmark import specs
from meltmark.errors import ConflictError
from meltmark.store import Store, utc_now
from meltmark.units import clean_code, clean_text, date_or_today, require_positive

# d2 constants by subgroup size (trials per operator-part cell).
_D2 = {2: 1.128, 3: 1.693, 4: 2.059, 5: 2.326}


def create_study(
    store: Store,
    actor: str | None,
    code: str,
    instrument_code: str,
    characteristic: str,
    tolerance_milli: int,
    kind: str = "gage_rr",
    unit: str = "",
    studied_on: str | None = None,
) -> dict[str, Any]:
    code = clean_code(code, "study code")
    kind = specs.check_member(kind, specs.MSA_STUDY_KINDS, "study kind")
    require_positive(tolerance_milli, "tolerance")
    with store.audited(actor, "create_msa_study", "msa_study", code) as entry:
        entry.detail = f"{instrument_code} {characteristic.strip()}"
        store.insert_unique(
            "INSERT INTO msa_studies (code, instrument_code, characteristic, kind, "
            "tolerance_milli, unit, studied_on, actor, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                code, clean_text(instrument_code, "instrument code"),
                clean_text(characteristic, "characteristic"), kind,
                tolerance_milli, unit.strip(),
                date_or_today(studied_on, "studied on"), entry.actor, utc_now(),
            ),
            "msa study",
            code,
        )  # fmt: skip
    return get_study(store, code)


def get_study(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code("SELECT * FROM msa_studies WHERE code = ?", code, "msa study", "study code")
    row["readings"] = store.rows(
        "SELECT * FROM msa_readings WHERE study_id = ? ORDER BY part_ref, operator, trial",
        (row["id"],),
    )
    return row


def list_studies(
    store: Store, instrument_code: str | None = None, verdict: str | None = None
) -> list[dict[str, Any]]:
    return store.filtered(
        "SELECT * FROM msa_studies",
        [
            ("instrument_code = ?", instrument_code),
            specs.member_filter("verdict = ?", verdict, specs.MSA_VERDICTS, "verdict"),
        ],
        "studied_on, code",
    )


def record_reading(
    store: Store,
    actor: str | None,
    code: str,
    study_code: str,
    part_ref: str,
    operator: str,
    trial: int,
    reading_milli: int,
) -> dict[str, Any]:
    code = clean_code(code, "reading code")
    require_positive(trial, "trial")
    with store.audited(actor, "msa_reading", "msa_study", study_code) as entry:
        study = get_study(store, study_code)
        if study["status"] != "open":
            raise ConflictError(f"study {study['code']} is {study['status']}")
        entry.code = study["code"]
        entry.detail = f"{part_ref.strip()} {operator.strip()} trial {trial}"
        store.insert_unique(
            "INSERT INTO msa_readings (code, study_id, part_ref, operator, trial, "
            "reading_milli, actor, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                code, study["id"], clean_text(part_ref, "part ref"),
                clean_text(operator, "operator"), trial, reading_milli,
                entry.actor, utc_now(),
            ),
            "msa reading",
            code,
        )  # fmt: skip
    return store.by_code(
        "SELECT * FROM msa_readings WHERE code = ?", code, "msa reading", "reading code"
    )

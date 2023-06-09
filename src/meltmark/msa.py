"""Measurement system analysis: gage repeatability and reproducibility
studies. Operators measure the same parts repeatedly; readings are
integer milli-units of the characteristic's unit.

The study computes equipment variation from within-operator ranges,
appraiser variation from operator means, and %GRR against the stated
tolerance: under 10% acceptable, 10-30% conditional, over 30%
unacceptable. Distinct categories (ndc) come from part variation."""

import math
from typing import Any

from meltmark import specs
from meltmark.errors import ConflictError, ValidationError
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


def analyse_study(store: Store, actor: str | None, code: str) -> dict[str, Any]:
    """Close a study with its %GRR verdict. Needs at least two
    operators, two parts and two trials in every cell."""
    with store.audited(actor, "analyse_msa_study", "msa_study", code) as entry:
        study = get_study(store, code)
        if study["status"] != "open":
            raise ConflictError(f"study {study['code']} is {study['status']}")
        cells: dict[tuple[str, str], list[int]] = {}
        for reading in study["readings"]:
            key = (reading["operator"], reading["part_ref"])
            cells.setdefault(key, []).append(int(reading["reading_milli"]))
        operators = sorted({op for op, _ in cells})
        parts = sorted({part for _, part in cells})
        if len(operators) < 2 or len(parts) < 2:
            raise ValidationError("a gage study needs two operators and two parts")
        trials = {len(values) for values in cells.values()}
        if len(cells) != len(operators) * len(parts) or len(trials) != 1:
            raise ValidationError("every operator must measure every part equally")
        trial_count = trials.pop()
        if trial_count not in _D2:
            raise ValidationError("trials per cell must be between 2 and 5")
        ranges = [max(values) - min(values) for values in cells.values()]
        ev = (sum(ranges) / len(ranges)) / _D2[trial_count]
        operator_means = []
        for operator in operators:
            values = [
                reading["reading_milli"]
                for reading in study["readings"]
                if reading["operator"] == operator
            ]
            operator_means.append(sum(values) / len(values))
        xdiff = max(operator_means) - min(operator_means)
        av_sq = max(
            (xdiff / _D2[len(operators)]) ** 2 - ev**2 / (len(parts) * trial_count),
            0.0,
        )
        grr = math.sqrt(ev**2 + av_sq)
        part_means = []
        for part in parts:
            values = [
                reading["reading_milli"]
                for reading in study["readings"]
                if reading["part_ref"] == part
            ]
            part_means.append(sum(values) / len(values))
        pv = (max(part_means) - min(part_means)) / _D2[len(parts)] if len(parts) in _D2 else 0.0
        grr_bp = round(6 * grr * 10_000 / int(study["tolerance_milli"]))
        verdict = (
            "acceptable" if grr_bp < 1000
            else "conditional" if grr_bp <= 3000
            else "unacceptable"
        )  # fmt: skip
        entry.code = study["code"]
        entry.detail = f"%GRR {grr_bp / 100:.1f} {verdict}"
        store.conn.execute(
            "UPDATE msa_studies SET status = 'closed', verdict = ?, grr_bp = ? WHERE id = ?",
            (verdict, grr_bp, study["id"]),
        )
    result = get_study(store, code)
    result["analysis"] = {
        "operators": operators,
        "parts": parts,
        "trials": trial_count,
        "equipment_variation_milli": round(ev, 3),
        "appraiser_variation_milli": round(math.sqrt(av_sq), 3),
        "grr_milli": round(grr, 3),
        "part_variation_milli": round(pv, 3),
        "ndc": int(1.41 * pv / grr) if grr else None,
        "grr_percent": grr_bp / 100,
    }
    return result


def msa_report(store: Store) -> dict[str, Any]:
    """Studies by verdict and instruments whose latest study failed."""
    studies = list_studies(store)
    latest: dict[str, dict[str, Any]] = {}
    for study in studies:
        latest[study["instrument_code"]] = study
    return {
        "studies_total": len(studies),
        "by_verdict": {
            verdict: sum(1 for s in studies if s["verdict"] == verdict)
            for verdict in specs.MSA_VERDICTS
        },
        "open_studies": [s["code"] for s in studies if s["status"] == "open"],
        "instruments_unacceptable": sorted(
            code for code, s in latest.items() if s["verdict"] == "unacceptable"
        ),
        "instruments_conditional": sorted(
            code for code, s in latest.items() if s["verdict"] == "conditional"
        ),
    }

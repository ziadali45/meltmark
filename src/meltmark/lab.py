"""Melt chemistry lab: spectrometer readings, correction additions, heat
release decisions, and certificates of analysis.

Readings are integer ppm per element (100 ppm = 1 basis point, so the
alloy specification in bp compares exactly). Correction arithmetic is
exact rational ceiling division: the grams that lift an element to its
target given the ferroalloy grade and recovery, never a float."""

from typing import Any

from meltmark import alloys, heats, specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store, utc_now
from meltmark.units import clean_code, code_filter, parse_moment


def record_reading(
    store: Store,
    actor: str | None,
    code: str,
    heat_code: str,
    sample_kind: str,
    elements_ppm: dict[str, int],
    taken_at: str | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """Record one spectrometer sample for a melted or planned heat. Every
    element must be a known symbol with a ppm value in 0..1,000,000, and
    the measured total cannot exceed 100%."""
    code = clean_code(code, "reading code")
    sample_kind = specs.check_member(sample_kind, specs.SAMPLE_KINDS, "sample kind")
    if not elements_ppm:
        raise ValidationError("a reading must measure at least one element")
    measured = {specs.check_element(k): v for k, v in elements_ppm.items()}
    for element, ppm in measured.items():
        if not (0 <= ppm <= 1_000_000):
            raise ValidationError(f"{element} must be 0..1000000 ppm, got {ppm}")
    if sum(measured.values()) > 1_000_000:
        raise ValidationError(f"measured elements sum to {sum(measured.values())} ppm, over 100%")
    stamp = parse_moment(taken_at, "taken at").isoformat() if taken_at else utc_now()
    with store.audited(actor, "record_reading", "heat", heat_code) as entry:
        heat = heats.get_heat(store, heat_code)
        if heat["status"] in ("poured", "cancelled"):
            raise ConflictError(f"heat {heat['code']} is {heat['status']}; lab is closed")
        entry.code = heat["code"]
        entry.detail = f"{code} {sample_kind} {len(measured)} elements"
        reading_id = store.insert_unique(
            "INSERT INTO spectrometer_readings (code, heat_id, sample_kind, taken_at, "
            "actor, notes, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (code, heat["id"], sample_kind, stamp, entry.actor, notes.strip(), utc_now()),
            "spectrometer reading",
            code,
        )
        for element in sorted(measured):
            store.conn.execute(
                "INSERT INTO reading_elements (reading_id, element, ppm) VALUES (?, ?, ?)",
                (reading_id, element, measured[element]),
            )
    return get_reading(store, code)


def get_reading(store: Store, code: str) -> dict[str, Any]:
    code = clean_code(code, "reading code")
    row = store.one_or_raise(
        "SELECT r.*, h.code AS heat_code, a.code AS alloy_code "
        "FROM spectrometer_readings r JOIN heats h ON h.id = r.heat_id "
        "JOIN alloys a ON a.id = h.alloy_id WHERE r.code = ?",
        (code,),
        "spectrometer reading",
        code,
    )
    row["elements"] = {
        e["element"]: e["ppm"]
        for e in store.rows(
            "SELECT element, ppm FROM reading_elements WHERE reading_id = ? ORDER BY element",
            (row["id"],),
        )
    }
    row["comparison"] = compare_reading(store, row)
    return row


def compare_reading(store: Store, reading: dict[str, Any]) -> dict[str, Any]:
    """Judge a reading against its alloy specification. Specified elements
    that were not measured fail as missing; measured elements outside the
    specification are reported, not silently dropped."""
    alloy = alloys.get_alloy(store, reading["alloy_code"])
    results: list[dict[str, Any]] = []
    for spec in alloy["chemistry"]:
        ppm = reading["elements"].get(spec["element"])
        if ppm is None:
            verdict = "missing"
        elif ppm < spec["min_bp"] * 100:
            verdict = "below_min"
        elif ppm > spec["max_bp"] * 100:
            verdict = "above_max"
        else:
            verdict = "in_range"
        results.append(
            {
                "element": spec["element"],
                "measured_ppm": ppm,
                "measured_bp": ppm // 100 if ppm is not None else None,
                "min_bp": spec["min_bp"],
                "max_bp": spec["max_bp"],
                "target_bp": spec["target_bp"],
                "verdict": verdict,
            }
        )
    specified = {r["element"] for r in results}
    return {
        "alloy_code": alloy["code"],
        "passed": bool(results) and all(r["verdict"] == "in_range" for r in results),
        "results": results,
        "unspecified_measured": sorted(set(reading["elements"]) - specified),
    }


def list_readings(
    store: Store, heat_code: str | None = None, sample_kind: str | None = None
) -> list[dict[str, Any]]:
    return store.filtered(
        "SELECT r.code, r.sample_kind, r.taken_at, r.actor, h.code AS heat_code "
        "FROM spectrometer_readings r JOIN heats h ON h.id = r.heat_id",
        [
            code_filter("h.code = ?", heat_code, "heat code"),
            specs.member_filter("r.sample_kind = ?", sample_kind, specs.SAMPLE_KINDS, "sample"),
        ],
        "r.taken_at, r.code",
    )


def latest_reading(store: Store, heat_code: str) -> dict[str, Any] | None:
    heat = heats.get_heat(store, heat_code)
    row = store.one(
        "SELECT code FROM spectrometer_readings WHERE heat_id = ? "
        "ORDER BY taken_at DESC, id DESC LIMIT 1",
        (heat["id"],),
    )
    return get_reading(store, row["code"]) if row else None


def _ceil_div(numerator: int, denominator: int) -> int:
    return -(-numerator // denominator)


def plan_correction(
    store: Store,
    heat_code: str,
    element: str,
    grade_bp: int,
    recovery_bp: int = 10_000,
    target_bp: int | None = None,
) -> dict[str, Any]:
    """Grams of ferroalloy that lift one element from the latest reading
    to its target (the alloy spec target, else the range midpoint).

    Exact ceiling division on the mass balance, so the predicted ppm
    after the addition is at or above target, never a float estimate.
    An element already above target gets a dilution plan instead: grams
    of element-free base metal that bring it down to target. Either plan
    is capped at MAX_CORRECTION_BP of the melt mass."""
    element = specs.check_element(element)
    if not (0 < grade_bp <= 10_000):
        raise ValidationError(f"ferroalloy grade must be 0..100%, got {grade_bp} bp")
    if not (0 < recovery_bp <= 10_000):
        raise ValidationError(f"recovery must be 0..100%, got {recovery_bp} bp")
    heat = heats.get_heat(store, heat_code)
    melt_g = int(heat["charge_mass_g"])
    if melt_g <= 0:
        raise ConflictError(f"heat {heat['code']} has no charge mass to correct")
    reading = latest_reading(store, heat_code)
    if reading is None or element not in reading["elements"]:
        raise ConflictError(f"heat {heat['code']} has no {element} reading to correct from")
    current_ppm = int(reading["elements"][element])
    if target_bp is None:
        alloy = alloys.get_alloy(store, heat["alloy_code"])
        spec = next((s for s in alloy["chemistry"] if s["element"] == element), None)
        if spec is None:
            raise ValidationError(
                f"alloy {alloy['code']} has no {element} specification; pass a target"
            )
        target_bp = spec["target_bp"] or (spec["min_bp"] + spec["max_bp"]) // 2
    if not (0 < target_bp <= 10_000):
        raise ValidationError(f"target must be 0..100%, got {target_bp} bp")
    target_ppm = target_bp * 100
    cap_g = melt_g * specs.MAX_CORRECTION_BP // 10_000
    if current_ppm == target_ppm:
        return {
            "heat_code": heat["code"],
            "element": element,
            "kind": "none",
            "grams": 0,
            "current_ppm": current_ppm,
            "target_ppm": target_ppm,
            "predicted_ppm": current_ppm,
            "cap_g": cap_g,
        }
    if current_ppm < target_ppm:
        denominator = grade_bp * recovery_bp - 100 * target_ppm
        if denominator <= 0:
            raise ValidationError(
                f"grade {grade_bp} bp at {recovery_bp} bp recovery can never "
                f"reach {target_bp} bp in the melt"
            )
        grams = _ceil_div(100 * melt_g * (target_ppm - current_ppm), denominator)
        kind = "addition"
        predicted = (current_ppm * melt_g + grams * grade_bp * recovery_bp // 100) // (
            melt_g + grams
        )
    else:
        grams = _ceil_div(melt_g * (current_ppm - target_ppm), target_ppm)
        kind = "dilution"
        predicted = current_ppm * melt_g // (melt_g + grams)
    if grams > cap_g:
        raise ConflictError(
            f"{kind} of {grams} g exceeds the correction cap {cap_g} g "
            f"({specs.MAX_CORRECTION_BP} bp of melt {melt_g} g); split or re-plan the heat"
        )
    return {
        "heat_code": heat["code"],
        "element": element,
        "kind": kind,
        "grams": grams,
        "grade_bp": grade_bp,
        "recovery_bp": recovery_bp,
        "current_ppm": current_ppm,
        "target_ppm": target_ppm,
        "predicted_ppm": predicted,
        "cap_g": cap_g,
        "reading_code": reading["code"],
    }

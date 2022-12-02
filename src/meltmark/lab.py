"""Melt chemistry lab: spectrometer readings, correction additions, heat
release decisions, and certificates of analysis.

Readings are integer ppm per element (100 ppm = 1 basis point, so the
alloy specification in bp compares exactly). Correction arithmetic is
exact rational ceiling division: the grams that lift an element to its
target given the ferroalloy grade and recovery, never a float."""

from typing import Any

from meltmark import alloys, heats, lots, specs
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


def record_correction(
    store: Store,
    actor: str | None,
    code: str,
    heat_code: str,
    element: str,
    *,
    grade_bp: int,
    recovery_bp: int = 10_000,
    target_bp: int | None = None,
) -> dict[str, Any]:
    """Record the planned correction addition as actually made. The plan is
    recomputed inside the transaction from the latest reading, so the
    stored grams and predicted ppm are the ones the rule produced."""
    code = clean_code(code, "correction code")
    with store.audited(actor, "correction", "heat", heat_code) as entry:
        plan = plan_correction(store, heat_code, element, grade_bp, recovery_bp, target_bp)
        if plan["kind"] != "addition" or plan["grams"] <= 0:
            raise ConflictError(
                f"heat {plan['heat_code']} {plan['element']} needs {plan['kind']}, "
                "not a correction addition"
            )
        heat = heats.get_heat(store, heat_code)
        entry.code = heat["code"]
        entry.detail = f"{code} {plan['element']} {plan['grams']}g"
        store.insert_unique(
            "INSERT INTO correction_additions (code, heat_id, element, grams, grade_bp, "
            "recovery_bp, predicted_ppm, actor, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                code,
                heat["id"],
                plan["element"],
                plan["grams"],
                grade_bp,
                recovery_bp,
                plan["predicted_ppm"],
                entry.actor,
                utc_now(),
            ),
            "correction addition",
            code,
        )
    return plan | {"code": code, "recorded": True}


def decide_heat(
    store: Store,
    actor: str | None,
    code: str,
    heat_code: str,
    decision: str,
    reason: str = "",
) -> dict[str, Any]:
    """Release or hold a heat on its latest final reading. Release needs a
    final reading that passes the alloy specification, unless a reason is
    recorded as an explicit override; a hold always needs its reason."""
    code = clean_code(code, "decision code")
    decision = specs.check_member(decision, specs.HEAT_DECISIONS, "decision")
    with store.audited(actor, f"heat_{decision}", "heat", heat_code) as entry:
        heat = heats.get_heat(store, heat_code)
        row = store.one(
            "SELECT code FROM spectrometer_readings WHERE heat_id = ? "
            "AND sample_kind = 'final' ORDER BY taken_at DESC, id DESC LIMIT 1",
            (heat["id"],),
        )
        if row is None:
            raise ConflictError(f"heat {heat['code']} has no final reading to decide on")
        reading = get_reading(store, row["code"])
        if decision == "released" and not reading["comparison"]["passed"] and not reason.strip():
            raise ConflictError(
                f"final reading {reading['code']} does not pass the "
                f"{heat['alloy_code']} specification; hold it or record an override reason"
            )
        if decision == "held" and not reason.strip():
            raise ValidationError("holding a heat needs a reason")
        entry.code = heat["code"]
        entry.detail = f"{code} reading={reading['code']}"
        store.insert_unique(
            "INSERT INTO heat_decisions (code, heat_id, reading_id, decision, reason, "
            "actor, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (code, heat["id"], reading["id"], decision, reason.strip(), entry.actor, utc_now()),
            "heat decision",
            code,
        )
    return heat_lab_status(store, heat_code)


def heat_lab_status(store: Store, heat_code: str) -> dict[str, Any]:
    """Where a heat stands with the lab: latest reading, latest decision,
    and whether pouring is blocked. The rule: an explicit hold blocks;
    a final reading with no release after it blocks; heats the lab has
    not engaged (no final reading) pour as before."""
    heat = heats.get_heat(store, heat_code)
    decision = store.one(
        "SELECT d.code, d.decision, d.reason, d.actor, d.created_at, "
        "r.code AS reading_code FROM heat_decisions d "
        "LEFT JOIN spectrometer_readings r ON r.id = d.reading_id "
        "WHERE d.heat_id = ? ORDER BY d.id DESC LIMIT 1",
        (heat["id"],),
    )
    final = store.one(
        "SELECT code FROM spectrometer_readings WHERE heat_id = ? "
        "AND sample_kind = 'final' ORDER BY taken_at DESC, id DESC LIMIT 1",
        (heat["id"],),
    )
    blocked_reason = None
    if decision is not None and decision["decision"] == "held":
        blocked_reason = f"heat {heat['code']} is held by the lab: {decision['reason']}"
    elif final is not None and (decision is None or decision["reading_code"] != final["code"]):
        blocked_reason = (
            f"heat {heat['code']} final reading {final['code']} has no release decision"
        )
    return {
        "heat_code": heat["code"],
        "alloy_code": heat["alloy_code"],
        "latest_final_reading": final["code"] if final else None,
        "decision": decision,
        "pour_blocked": blocked_reason is not None,
        "blocked_reason": blocked_reason,
    }


def certificate_of_analysis(store: Store, heat_code: str) -> dict[str, Any]:
    """Certificate of analysis data for one heat: alloy specification,
    final reading in ppm and bp, corrections made, release decision, and
    the lots poured from the heat. A heat without a final reading gets
    a certificate that says so instead of inventing chemistry."""
    heat = heats.get_heat(store, heat_code)
    alloy = alloys.get_alloy(store, heat["alloy_code"])
    status = heat_lab_status(store, heat_code)
    reading = None
    if status["latest_final_reading"]:
        reading = get_reading(store, status["latest_final_reading"])
    corrections = store.rows(
        "SELECT code, element, grams, grade_bp, recovery_bp, predicted_ppm, actor, "
        "created_at FROM correction_additions WHERE heat_id = ? ORDER BY id",
        (heat["id"],),
    )
    heat_lots = store.rows(
        "SELECT l.code AS lot_code, o.code AS order_code, c.code AS customer_code "
        "FROM lots l JOIN molds m ON m.id = l.mold_id "
        "JOIN orders o ON o.id = l.order_id JOIN customers c ON c.id = o.customer_id "
        "WHERE m.heat_id = ? ORDER BY l.code",
        (heat["id"],),
    )
    return {
        "heat_code": heat["code"],
        "alloy_code": alloy["code"],
        "alloy_name": alloy["name"],
        "furnace_code": heat["furnace_code"],
        "heat_status": heat["status"],
        "specification": alloy["chemistry"],
        "final_reading": (
            {
                "code": reading["code"],
                "taken_at": reading["taken_at"],
                "elements_ppm": reading["elements"],
                "comparison": reading["comparison"],
            }
            if reading
            else None
        ),
        "corrections": corrections,
        "decision": status["decision"],
        "lots": heat_lots,
    }


def lot_certificate(store: Store, lot_code: str) -> dict[str, Any]:
    """Certificate of analysis for the heat behind one casting lot."""
    lot = lots.get_lot(store, lot_code)
    mold = store.one(
        "SELECT h.code AS heat_code FROM molds m LEFT JOIN heats h ON h.id = m.heat_id "
        "WHERE m.code = ?",
        (lot["mold_code"],),
    )
    if mold is None or mold["heat_code"] is None:
        raise ConflictError(f"lot {lot['code']} has no heat to certify")
    return certificate_of_analysis(store, mold["heat_code"]) | {"lot_code": lot["code"]}

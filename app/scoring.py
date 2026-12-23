"""Deterministic, explainable powered-site qualification scoring."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timezone
from math import isfinite, isclose
from typing import Any

INTENDED_USES = ("Bitcoin mining", "AI data center", "both")


@dataclass(frozen=True)
class Factor:
    key: str
    label: str
    weight: int
    positive: str
    missing: str
    blocker: str | None = None


BITCOIN_FACTORS = (
    Factor("power_ready", "Power ready now", 20, "Power is ready now", "Confirm whether power is ready now", "No power-ready date or status"),
    Factor("available_mw", "Available MW", 15, "Capacity is useful for mining scale", "Confirm firm available MW", "No available MW stated"),
    Factor("power_price", "Power price", 15, "Known power pricing supports underwriting", "Confirm all-in power price and tariff structure"),
    Factor("utility_status", "Utility/interconnection", 10, "Utility/interconnection status is advanced", "Confirm utility, interconnection, and deliverability evidence", "Interconnection status is unresolved"),
    Factor("grid_or_gas", "Power source", 8, "Power-source pathway is identified", "Confirm grid or gas-to-power pathway"),
    Factor("expansion_capacity", "Expansion capacity", 7, "Expansion potential supports phased deployment", "Confirm expansion MW, schedule, and constraints"),
    Factor("land_size", "Land", 6, "Land information supports site layout", "Confirm usable acreage, zoning, and setbacks"),
    Factor("permitting_status", "Permitting", 6, "Permitting path is identified", "Confirm permits, zoning, and environmental status", "Permitting path is unresolved"),
    Factor("lease_sale_jv", "Commercial structure", 4, "Lease/sale/JV path is identified", "Confirm lease, sale, or JV structure"),
    Factor("energization_rfs_date", "Energization/RFS", 4, "Energization/RFS timing is stated", "Confirm energization/RFS date and milestones"),
    Factor("fiber", "Fiber", 3, "Fiber availability supports operations", "Confirm carrier, route, redundancy, and committed capacity"),
    Factor("water", "Water", 2, "Water information supports site planning", "Confirm water source, rights, and cooling constraints"),
)

AI_FACTORS = (
    Factor("power_ready", "Power ready now", 14, "Power is ready now", "Confirm whether power is ready now", "No power-ready date or status"),
    Factor("available_mw", "Available MW", 11, "Capacity is useful for AI/data-center scale", "Confirm firm available MW", "No available MW stated"),
    Factor("power_price", "Power price", 8, "Known power pricing supports underwriting", "Confirm all-in power price and tariff structure"),
    Factor("utility_status", "Utility/interconnection", 10, "Utility/interconnection status is advanced", "Confirm utility, interconnection, and deliverability evidence", "Interconnection status is unresolved"),
    Factor("grid_or_gas", "Power source", 5, "Power-source pathway is identified", "Confirm grid or gas-to-power pathway"),
    Factor("fiber", "Fiber", 15, "Fiber information supports low-latency operations", "Confirm carrier, route, redundancy, latency, and committed capacity", "Fiber is not confirmed"),
    Factor("water", "Water", 10, "Water information supports cooling planning", "Confirm water source, rights, quality, and cooling design", "Cooling/water path is unresolved"),
    Factor("expansion_capacity", "Expansion capacity", 8, "Expansion potential supports phased AI growth", "Confirm expansion MW, schedule, and constraints"),
    Factor("permitting_status", "Permitting", 8, "Permitting path is identified", "Confirm permits, zoning, environmental, and data-center approvals", "Permitting path is unresolved"),
    Factor("land_size", "Land", 4, "Land information supports campus layout", "Confirm usable acreage, zoning, setbacks, and flood risk"),
    Factor("energization_rfs_date", "Energization/RFS", 4, "Energization/RFS timing is stated", "Confirm energization/RFS date and milestones"),
    Factor("lease_sale_jv", "Commercial structure", 3, "Commercial path is identified", "Confirm lease, sale, or JV structure"),
)


def _present(value: Any) -> bool:
    return value is not None and value != [] and (not isinstance(value, str) or bool(value.strip()))


def _number(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    try:
        parsed = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return parsed if isfinite(parsed) else None


def _normalized(value: Any) -> str:
    return str(value).strip().lower() if _present(value) else ""


def _parse_date(value: Any) -> date | None:
    try:
        return date.fromisoformat(str(value))
    except (TypeError, ValueError):
        return None


def _yes(value: Any) -> bool:
    return str(value).strip().lower() in {"yes", "true", "y", "1"}


def _status_score(value: Any, good: set[str], partial: set[str]) -> int:
    normalized = _normalized(value)
    if normalized in good:
        return 100
    if normalized in partial:
        return 55
    return 0


UTILITY_CURRENT = {"energized", "interconnected", "ready", "commissioned", "operational"}
UTILITY_PENDING = {"executed interconnection agreement", "advanced", "in progress", "study complete", "queued", "planned"}
PERMIT_CURRENT = {"complete", "permitted", "approved", "ready"}
PERMIT_PENDING = {"in progress", "substantially complete", "zoned"}
FIBER_CURRENT = {"available", "on-site", "dark fiber", "lit fiber"}
WATER_CURRENT = {"available", "on-site", "secured", "municipal", "reclaimed"}
SOURCE_CURRENT = {"grid", "gas-to-power", "gas", "grid + gas-to-power", "hydro", "wind", "solar", "geothermal", "nuclear"}
NEGATIVE = {"no", "false", "unavailable", "not available", "denied", "rejected", "not ready", "not connected", "none", "expired"}
SOURCE_KEYS = {f.key for f in BITCOIN_FACTORS + AI_FACTORS} | {"gas"}


def _factor_percent(key: str, site: dict[str, Any], as_of: date) -> int:
    value = site.get(key)
    if key == "power_ready":
        return 100 if _yes(value) else 0
    if key == "available_mw":
        mw = _number(value)
        return 100 if mw is not None and mw >= 20 else 80 if mw is not None and mw >= 10 else 60 if mw is not None and mw >= 5 else 35 if mw is not None and mw > 0 else 0
    if key == "power_price":
        price = _number(value)
        if price is None or price <= 0:
            return 0
        return 100 if price <= 0.05 else 80 if price <= 0.07 else 55 if price <= 0.10 else 25
    if key == "utility_status":
        return _status_score(value, UTILITY_CURRENT, UTILITY_PENDING)
    if key == "grid_or_gas":
        return _status_score(value, SOURCE_CURRENT, {"planned", "available nearby", "under development"})
    if key == "permitting_status":
        return _status_score(value, PERMIT_CURRENT, PERMIT_PENDING)
    if key == "energization_rfs_date":
        rfs = _parse_date(value)
        if rfs is None:
            return 0
        days = (rfs - as_of).days
        return 100 if days <= 0 and _yes(site.get("power_ready")) else 75 if 0 < days <= 90 else 55 if 90 < days <= 365 else 35 if 365 < days <= 730 else 20 if days > 730 else 0
    if key == "fiber":
        return _status_score(value, FIBER_CURRENT, {"nearby", "planned", "feasible"})
    if key == "water":
        return _status_score(value, WATER_CURRENT, {"nearby", "planned", "feasible"})
    if key == "expansion_capacity":
        capacity = _number(value)
        return 100 if capacity is not None and capacity >= 20 else 75 if capacity is not None and capacity >= 10 else 45 if capacity is not None and capacity > 0 else 0
    if key == "land_size":
        acres = _number(value)
        return 100 if acres is not None and acres >= 100 else 75 if acres is not None and acres >= 40 else 50 if acres is not None and acres >= 10 else 25 if acres is not None and acres > 0 else 0
    if key == "lease_sale_jv":
        return _status_score(value, {"lease", "sale", "jv", "joint venture", "lease / sale / jv"}, {"flexible", "under discussion", "available"})
    return 0


def _claims_equal(field: str, left: Any, right: Any) -> bool:
    if field == "power_ready":
        normalized = {"true", "yes", "y", "1", "false", "no", "n", "0"}
        if _normalized(left) not in normalized or _normalized(right) not in normalized:
            return False
        return _yes(left) == _yes(right)
    if field in {"available_mw", "power_price", "land_size", "expansion_capacity"}:
        a, b = _number(left), _number(right)
        return a is not None and b is not None and isclose(a, b, rel_tol=1e-9, abs_tol=1e-12)
    if field == "energization_rfs_date":
        a, b = _parse_date(left), _parse_date(right)
        return a is not None and a == b
    return _normalized(left) == _normalized(right)


def _evidence_conflicts(site: dict[str, Any], relevant: set[str], as_of: date) -> list[dict[str, str]]:
    conflicts = []
    for e in site.get("evidence", []) or []:
        if not isinstance(e, dict):
            continue
        field = e.get("field")
        stated = e.get("claimed_value")
        observed = _parse_date(e.get("observed_on"))
        if field not in relevant or not _present(stated) or not _present(site.get(field)) or observed is None or observed > as_of:
            continue
        if not _claims_equal(field, site[field], stated):
            conflicts.append({"field": str(field), "status": "UNKNOWN",
                              "reason": f"Conflicting reported values for {field}: input {site[field]} versus dated reference {stated} ({observed.isoformat()})",
                              "next_question": f"Reconcile conflicting {field} values against original evidence before using this result."})
    return conflicts


def _readiness_gates(site: dict[str, Any], track: str, as_of: date) -> list[dict[str, str]]:
    """Hard gates never become READY on the strength of unrelated weighted factors."""
    gates: list[dict[str, str]] = []
    def add(field: str, status: str, reason: str, question: str) -> None:
        gates.append({"field": field, "status": status, "reason": reason, "next_question": question})

    power = site.get("power_ready")
    power_status = "PASS" if _yes(power) else "FAIL" if _normalized(power) in NEGATIVE | {"0", "n"} else "UNKNOWN"
    add("power_ready", power_status,
        "Power is explicitly reported available now" if power_status == "PASS" else "Power is not explicitly available now",
        "Can the site deliver power to the intended load today? Obtain current commissioning or metering evidence.")

    mw = _number(site.get("available_mw"))
    capacity_status = "PASS" if mw is not None and mw > 0 else "FAIL" if mw is not None else "UNKNOWN"
    required = _number(site.get("required_mw"))
    if capacity_status == "PASS" and required is not None and (required <= 0 or mw < required):
        capacity_status = "FAIL"
    capacity_reason = ("Reported deliverable capacity meets the stated load" if required is not None else "Positive available MW reported; specific target load not supplied") if capacity_status == "PASS" else "No sufficient positive deliverable capacity confirmed"
    add("available_mw", capacity_status, capacity_reason, "Confirm net firm MW at the customer connection point, not nameplate or expansion capacity.")

    utility = _normalized(site.get("utility_status"))
    utility_status = "PASS" if utility in UTILITY_CURRENT else "FAIL" if utility in NEGATIVE or utility in UTILITY_PENDING else "UNKNOWN"
    add("utility_status", utility_status,
        "Utility/generation status reported operational" if utility_status == "PASS" else "An agreement, queue or unknown status does not prove live deliverability",
        "Request signed commissioning evidence, energized transformer/generator availability, and contracted deliverability.")

    source = _normalized(site.get("grid_or_gas"))
    source_status = "PASS" if source in SOURCE_CURRENT else "FAIL" if source in NEGATIVE | {"planned", "available nearby", "under development"} else "UNKNOWN"
    add("grid_or_gas", source_status, "Power-source pathway reported" if source_status == "PASS" else "Operational power source is not established",
        "Identify operational power generation or supply and capacity available at the site.")
    if source in {"gas", "gas-to-power", "grid + gas-to-power"}:
        gas = _normalized(site.get("gas"))
        status = "PASS" if gas in {"available", "secured", "on-site", "firm", "contracted"} else "FAIL" if gas in NEGATIVE | {"planned", "nearby", "under development"} else "UNKNOWN"
        add("gas", status, "Gas supply reported available" if status == "PASS" else "Firm gas supply not confirmed", "Confirm fuel supply, pressure, flow and generator net output for the planned load.")

    rfs_raw = site.get("energization_rfs_date")
    rfs = _parse_date(rfs_raw)
    if rfs is not None and rfs > as_of:
        add("energization_rfs_date", "FAIL", f"Reported RFS date {rfs.isoformat()} is in the future", "Reconcile claims of immediate readiness with future energization date.")
    elif _present(rfs_raw) and rfs is None:
        add("energization_rfs_date", "UNKNOWN", "RFS date is not a valid ISO calendar date", "Supply a valid YYYY-MM-DD date.")
    else:
        add("energization_rfs_date", "PASS" if rfs is not None else "UNKNOWN", "Reported date is not future" if rfs is not None else "No energization date supplied",
            "Obtain dated operational evidence; a past date alone does not prove current readiness.")

    permit = _normalized(site.get("permitting_status"))
    permit_status = "PASS" if permit in PERMIT_CURRENT else "FAIL" if permit in NEGATIVE or permit in PERMIT_PENDING else "UNKNOWN"
    add("permitting_status", permit_status, "Permit status reported approved" if permit_status == "PASS" else "Approval for intended use is not confirmed",
        "Confirm permits and zoning for the intended operation with the competent authority.")
    if track == "AI data center":
        for field, current in (("fiber", FIBER_CURRENT), ("water", WATER_CURRENT)):
            status_value = _normalized(site.get(field))
            status = "PASS" if status_value in current else "FAIL" if status_value in NEGATIVE | {"nearby", "planned", "feasible"} else "UNKNOWN"
            add(field, status, f"{field.title()} pathway reported available" if status == "PASS" else f"{field.title()} pathway not secured",
                f"Confirm {field} rights, committed supply, route or engineering alternative appropriate for the design.")
    critical = {g["field"] for g in gates}
    gates.extend(_evidence_conflicts(site, critical, as_of))
    return gates


def _score_track(site: dict[str, Any], factors: tuple[Factor, ...], as_of: date) -> tuple[int, list[str], list[str], list[dict[str, Any]]]:
    score = 0.0
    positives: list[str] = []
    missing: list[str] = []
    breakdown: list[dict[str, Any]] = []
    for factor in factors:
        value = site.get(factor.key)
        pct = _factor_percent(factor.key, site, as_of)
        points = factor.weight * pct / 100
        score += points
        state = "unknown" if not _present(value) else "unrecognized_or_negative" if pct == 0 else "reported"
        if state != "reported":
            missing.append(factor.missing)
        if pct >= 75:
            positives.append(factor.positive)
        breakdown.append({"field": factor.key, "label": factor.label, "weight": factor.weight, "score_percent": pct,
                          "weighted_points": round(points, 3), "input_state": state})
    return round(score), positives, missing, breakdown


def _classification(score: int, gates: list[dict[str, str]]) -> str:
    raw = "READY" if score >= 80 else "NEAR READY" if score >= 60 else "NEEDS DEVELOPMENT" if score >= 35 else "NOT SUITABLE"
    if raw in {"READY", "NEAR READY"} and any(g["status"] == "FAIL" for g in gates):
        return "NEEDS DEVELOPMENT"
    if raw == "READY" and any(g["status"] == "UNKNOWN" for g in gates):
        return "NEAR READY"
    return raw


def _evidence_summary(site: dict[str, Any], factors: tuple[Factor, ...], as_of: date) -> dict[str, Any]:
    """References are self-reported, never fetched or verified by this service."""
    records = site.get("evidence", []) or []
    by_field: dict[str, list[dict[str, Any]]] = {}
    for record in records:
        if not isinstance(record, dict):
            continue
        key = record.get("field")
        if key not in SOURCE_KEYS:
            continue
        observed = _parse_date(record.get("observed_on"))
        if observed is None:
            continue
        reference = str(record.get("reference", "")).strip()
        if not reference:
            continue
        if not _present(site.get(key)):
            continue
        if observed > as_of:
            state = "future_reference_not_counted"
        elif (as_of - observed).days > 180:
            state = "stale_user_reference"
        else:
            state = "current_user_reference"
        by_field.setdefault(key, []).append({"field": key, "reference": reference, "observed_on": observed.isoformat(), "state": state, "claimed_value": record.get("claimed_value")})
    fields = [
        {"field": f.key, "weight": f.weight, "state": "unknown" if not _present(site.get(f.key)) else
         ("current_user_reference" if any(r["state"] == "current_user_reference" for r in by_field.get(f.key, []))
          else "stale_user_reference" if any(r["state"] == "stale_user_reference" for r in by_field.get(f.key, [])) else "self_reported"),
         "references": by_field.get(f.key, [])}
        for f in factors
    ]
    return {"known_input_weight_percent": sum(f["weight"] for f in fields if f["state"] != "unknown"),
            "referenced_input_weight_percent": sum(f["weight"] for f in fields if f["state"] == "current_user_reference"),
            "independently_verified": False, "fields": fields}


def qualify(site: dict[str, Any], *, as_of: date | None = None) -> dict[str, Any]:
    assessment_date = as_of or _parse_date(site.get("as_of")) or datetime.now(timezone.utc).date()
    intended = site.get("intended_use", "both")
    if intended not in INTENDED_USES:
        intended = "both"
    tracks = []
    for name, factors in (("Bitcoin mining", BITCOIN_FACTORS), ("AI data center", AI_FACTORS)):
        score, positives, missing, breakdown = _score_track(site, factors, assessment_date)
        gates = _readiness_gates(site, name, assessment_date)
        classification = _classification(score, gates)
        blockers = [g["reason"] for g in gates if g["status"] != "PASS"]
        questions = [g["next_question"] for g in gates if g["status"] != "PASS"]
        tracks.append({"name": name, "score": score, "classification": classification, "basis": "weighted screening rubric, no imputed unknowns",
                       "gates": gates, "factors": breakdown, "evidence": _evidence_summary(site, factors, assessment_date),
                       "positives": positives, "missing_information": missing, "blockers": blockers, "questions": questions})
    bitcoin, ai = tracks
    relevant = tracks if intended == "both" else [bitcoin if intended == "Bitcoin mining" else ai]
    order = ["NOT SUITABLE", "NEEDS DEVELOPMENT", "NEAR READY", "READY"]
    classification = min((t["classification"] for t in relevant), key=order.index)
    def dedup(key: str, values: list[dict[str, Any]]) -> list[str]:
        return list(dict.fromkeys(item for t in values for item in t[key]))
    warnings = ["Scores use reported inputs, not independent engineering or utility verification. READY means screening-ready, not energized-site certification."]
    if any(g["field"] == "energization_rfs_date" and g["status"] == "FAIL" for t in tracks for g in t["gates"]) and _yes(site.get("power_ready")):
        warnings.append("Conflicting inputs: power reported ready now alongside a future RFS date.")
    if _number(site.get("power_price")) is not None and _number(site["power_price"]) <= 0:
        warnings.append("Nonpositive electricity tariff receives no credit; confirm all-in contracted price and units.")
    price = _number(site.get("power_price"))
    price_scope = site.get("price_scope", "unknown")
    economics = {"price_usd_kwh": price if price is not None and price > 0 else None,
                 "price_usd_mwh": round(price * 1000, 9) if price is not None and price > 0 else None,
                 "scope": price_scope, "is_reported_all_in": price_scope == "all_in"}
    if price_scope != "all_in":
        warnings.append("Electricity price is not confirmed all-in; hosting, generation, demand charges, O&M and taxes may be additional.")
    missing = dedup("missing_information", relevant)
    questions = list(dict.fromkeys(dedup("questions", relevant) + missing))
    return {
        "bitcoin_mining_readiness": bitcoin,
        "ai_data_center_readiness": ai,
        "key_positives": dedup("positives", relevant),
        "missing_information": missing,
        "major_blockers": dedup("blockers", relevant),
        "recommended_next_questions": questions[:12],
        "classification": classification,
        "intended_use": intended,
        "assessment_date": assessment_date.isoformat(),
        "warnings": warnings,
        "economics": economics,
        "method": {"version": "2.0-evidence-gates", "deterministic": True, "unknowns_are_not_guessed": True,
                   "scores_are_not_advice": True, "hard_gates_override_weighted_score": True,
                   "evidence_is_user_reported_not_verified": True},
    }

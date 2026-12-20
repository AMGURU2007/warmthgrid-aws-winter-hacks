"""Priority-based winter relief allocation engine (deterministic, zero extra deps)."""

from __future__ import annotations

from typing import Dict, List, Tuple

from .pin_data import haversine_km

ITEM_TYPES = ("blankets", "jackets", "heaters", "mats")

URGENCY_WEIGHTS: Dict[str, float] = {
    "critical": 1.0,
    "high": 0.72,
    "medium": 0.42,
    "low": 0.20,
}

# Threshold above which cold severity tapers to 0.0
TEMP_COMFORT_THRESHOLD_C = 12.0


def clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, value))


def compute_cold_factor(feels_like_c: float) -> float:
    """0.0 at >= 12°C, rising smoothly to 1.0 at <= -2°C."""
    return clamp((TEMP_COMFORT_THRESHOLD_C - float(feels_like_c)) / 14.0, 0.0, 1.0)


def compute_urgency_factor(urgency: str, vulnerability_score: float = 0.5) -> float:
    base = URGENCY_WEIGHTS.get(str(urgency or "medium").lower(), 0.42)
    vuln = clamp(float(vulnerability_score), 0.0, 1.0)
    return clamp(0.70 * base + 0.30 * vuln, 0.0, 1.0)


def compute_deficit_factor(need: int, fulfilled: int) -> float:
    need_i = max(int(need), 0)
    if need_i == 0:
        return 0.0
    gap = max(0, need_i - max(int(fulfilled), 0))
    return clamp(gap / need_i, 0.0, 1.0)


def compute_proximity_factor(distance_km: float) -> float:
    """1.0 when co-located, ~0.5 at 20 km, ~0.17 at 100 km."""
    return clamp(1.0 / (1.0 + max(0.0, float(distance_km)) / 20.0), 0.0, 1.0)


def score_match(shelter: Dict[str, object], donation: Dict[str, object], item_type: str) -> Dict[str, object]:
    """Explainable 0..100 dispatch score for a (shelter, donation, item_type) pair."""
    needs = dict(shelter.get("needs") or {})
    fulfilled = dict(shelter.get("fulfilled") or {})
    need_qty = int(needs.get(item_type, 0))
    done_qty = int(fulfilled.get(item_type, 0))

    feels_like = float(shelter.get("feels_like_c", shelter.get("current_temp_c", 10.0)))
    cold_f = compute_cold_factor(feels_like)
    urg_f = compute_urgency_factor(
        str(shelter.get("urgency", "medium")),
        float(shelter.get("vulnerability_score", 0.5)),
    )
    def_f = compute_deficit_factor(need_qty, done_qty)
    dist_km = haversine_km(
        float(donation.get("lat", 28.61)),
        float(donation.get("lng", 77.21)),
        float(shelter.get("lat", 28.61)),
        float(shelter.get("lng", 77.21)),
    )
    prox_f = compute_proximity_factor(dist_km)

    total = round(100.0 * (0.35 * cold_f + 0.25 * urg_f + 0.25 * def_f + 0.15 * prox_f), 1)
    return {
        "score": total,
        "distance_km": dist_km,
        "breakdown": {
            "cold_severity": round(cold_f * 100, 1),
            "urgency_vulnerability": round(urg_f * 100, 1),
            "deficit_ratio": round(def_f * 100, 1),
            "proximity": round(prox_f * 100, 1),
        },
    }


def compute_allocation_plan(
    shelters: List[Dict[str, object]],
    donations: List[Dict[str, object]],
    item_filter: str | None = None,
) -> Dict[str, object]:
    """Compute a deterministic, explainable partial-fill allocation plan.

    First prioritizes shelters by cold severity + urgency + unmet deficit ratio,
    then picks the highest-scoring compatible donations (favoring proximity and
    minimizing stranded single-unit shards when scores tie).
    """
    remaining_stock: Dict[str, int] = {
        str(d["donation_id"]): max(0, int(d.get("quantity_available", 0)))
        for d in donations
    }
    donation_by_id: Dict[str, Dict[str, object]] = {
        str(d["donation_id"]): d for d in donations
    }

    target_items = [item_filter] if item_filter in ITEM_TYPES else list(ITEM_TYPES)

    # Build deficit queue sorted by shelter need severity (highest first)
    deficits: List[Tuple[float, Dict[str, object], str, int]] = []
    total_requested_gap = 0
    for s in shelters:
        if not s.get("active", True):
            continue
        needs = dict(s.get("needs") or {})
        fulfilled = dict(s.get("fulfilled") or {})
        feels_like = float(s.get("feels_like_c", s.get("current_temp_c", 10.0)))
        cold_f = compute_cold_factor(feels_like)
        urg_f = compute_urgency_factor(
            str(s.get("urgency", "medium")),
            float(s.get("vulnerability_score", 0.5)),
        )
        for item in target_items:
            gap = max(0, int(needs.get(item, 0)) - int(fulfilled.get(item, 0)))
            if gap <= 0:
                continue
            def_f = compute_deficit_factor(int(needs.get(item, 0)), int(fulfilled.get(item, 0)))
            shelter_rank = 0.45 * cold_f + 0.30 * urg_f + 0.25 * def_f
            deficits.append((shelter_rank, s, item, gap))
            total_requested_gap += gap

    deficits.sort(key=lambda row: (-row[0], float(row[1].get("feels_like_c", 99.0)), str(row[1].get("shelter_id"))))

    allocations: List[Dict[str, object]] = []
    unmet: List[Dict[str, object]] = []
    total_allocated = 0

    for _rank, shelter, item, gap in deficits:
        need_left = gap
        candidates: List[Tuple[float, int, str, Dict[str, object]]] = []
        for d_id, avail in remaining_stock.items():
            if avail <= 0:
                continue
            don = donation_by_id[d_id]
            if str(don.get("item_type")) != item:
                continue
            scored = score_match(shelter, don, item)
            # Prefer cleaner fills when scores are very close
            waste = abs(avail - need_left)
            candidates.append((float(scored["score"]), -waste, d_id, scored))

        candidates.sort(key=lambda row: (-row[0], -row[1], row[2]))

        for score_val, _neg_waste, d_id, scored in candidates:
            if need_left <= 0:
                break
            avail = remaining_stock[d_id]
            if avail <= 0:
                continue
            qty = min(avail, need_left)
            don = donation_by_id[d_id]
            remaining_stock[d_id] -= qty
            need_left -= qty
            total_allocated += qty
            allocations.append({
                "shelter_id": str(shelter["shelter_id"]),
                "shelter_name": str(shelter.get("name", "")),
                "shelter_pin": str(shelter.get("pin_code", "")),
                "shelter_city": str(shelter.get("city", "")),
                "shelter_feels_like_c": float(shelter.get("feels_like_c", shelter.get("current_temp_c", 0.0))),
                "shelter_urgency": str(shelter.get("urgency", "medium")),
                "shelter_version": int(shelter.get("version", 1)),
                "donation_id": d_id,
                "donor_name": str(don.get("donor_name", "")),
                "collection_point": str(don.get("collection_point", "")),
                "donor_pin": str(don.get("pin_code", "")),
                "donation_version": int(don.get("version", 1)),
                "item_type": item,
                "quantity": qty,
                "distance_km": float(scored["distance_km"]),
                "priority_score": score_val,
                "score_breakdown": scored["breakdown"],
            })

        if need_left > 0:
            unmet.append({
                "shelter_id": str(shelter["shelter_id"]),
                "shelter_name": str(shelter.get("name", "")),
                "pin_code": str(shelter.get("pin_code", "")),
                "feels_like_c": float(shelter.get("feels_like_c", shelter.get("current_temp_c", 0.0))),
                "urgency": str(shelter.get("urgency", "medium")),
                "item_type": item,
                "unmet_quantity": need_left,
            })

    total_available_before = sum(
        max(0, int(d.get("quantity_available", 0)))
        for d in donations
        if str(d.get("item_type")) in target_items
    )
    coverage_pct = (
        round(100.0 * total_allocated / total_requested_gap, 1)
        if total_requested_gap > 0
        else 100.0
    )

    return {
        "allocations": allocations,
        "unmet": unmet,
        "summary": {
            "total_allocations": len(allocations),
            "total_units_allocated": total_allocated,
            "total_units_needed": total_requested_gap,
            "total_units_unmet": max(0, total_requested_gap - total_allocated),
            "total_available_before": total_available_before,
            "coverage_pct": coverage_pct,
        },
    }

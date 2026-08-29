"""
Model 3 — Competitive Pricing (geo-proximity aware).

Architecture note: Model 3 is a PRICING layer, not a recommendation layer.
It adjusts the lot's own price based on competitor context. The separate
recommendation engine uses Model 3 prices as inputs, applies user preferences
and scoring, and selects the best lot for the driver.
"""
import math
import numpy as np
from backend.config.settings import (
    PRICE_MIN, PRICE_MAX,
    M3_PROXIMITY_RADIUS_KM,
    M3_REROUTE_OCC_THRESHOLD,
    M3_REROUTE_W_AVAIL, M3_REROUTE_W_PRICE, M3_REROUTE_W_DIST,
)
from backend.pricing import model2


# ─────────────────────────────────────────────────────────────────────────────

def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """
    Great-circle distance in kilometres between two (lat, lon) points
    using the Haversine formula. Accurate to within ~0.5% for typical urban distances.
    """
    R = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi    = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))


def _reroute_score(occ_rate: float, price: float, dist_km: float) -> float:
    """
    Compute a rerouting attractiveness score for a candidate lot.

    Score = w_avail*(1 - occ) + w_price*(1 - price/PRICE_MAX) + w_dist*(1 - dist/radius)

    Higher is better. Completely full lots (occ >= 1.0) must be excluded
    by the caller before invoking this function.

    Weights:
        Availability dominates (0.5) — an empty lot is the primary goal.
        Price matters (0.3)          — cheaper is preferred.
        Proximity matters (0.2)      — closer is slightly preferred.
    """
    s_avail = M3_REROUTE_W_AVAIL * (1.0 - occ_rate)
    s_price = M3_REROUTE_W_PRICE * (1.0 - price / PRICE_MAX)
    s_dist  = M3_REROUTE_W_DIST  * max(0.0, 1.0 - dist_km / M3_PROXIMITY_RADIUS_KM)
    return s_avail + s_price + s_dist


def find_nearby(
    lat: float,
    lon: float,
    lot_locations: dict[str, tuple[float, float]],
    exclude_id: str,
    radius_km: float = M3_PROXIMITY_RADIUS_KM,
) -> list[tuple[float, str]]:
    """
    Return list of (distance_km, lot_id) for lots within radius_km.
    Excludes the current lot (exclude_id).
    """
    result = []
    for lid, (clat, clon) in lot_locations.items():
        if lid == exclude_id:
            continue
        dist = haversine_km(lat, lon, clat, clon)
        if dist <= radius_km:
            result.append((dist, lid))
    return sorted(result, key=lambda x: x[0])


def compute_price(
    lot_id:           str,
    occupancy_rate:   float,
    queue_length:     float,
    traffic_level:    float,
    is_special_day:   int,
    vehicle_weight:   float,
    lat:              float,
    lon:              float,
    competitor_prices: dict[str, float],   # {lot_id: model2_price}
    competitor_occ:    dict[str, float],   # {lot_id: occ_rate}
    lot_locations:     dict[str, tuple[float, float]],
) -> tuple[float, str | None, list[dict]]:
    """
    Competitive pricing model.

    NOTE on BHMMBMMBX01: this lot has geographically anomalous coordinates
    (lat≈20.0, lon≈78.0) and lies outside the 2 km radius of all other lots.
    The cause is unknown. Effect: no competitors are found, so this lot's
    Model 3 price equals its Model 2 price.

    Parameters
    ----------
    lot_id            : current lot ID
    occupancy_rate    : occupancy / capacity, pre-clamped to [0, 1]
    queue_length      : vehicles waiting
    traffic_level     : 0=low, 1=avg, 2=high
    is_special_day    : 1 if event/holiday, else 0
    vehicle_weight    : encoded vehicle type (0.5 bike, 1.0 car, 1.5 truck)
    lat, lon          : current lot coordinates
    competitor_prices : {lot_id: model2_price} for all other lots this period
    competitor_occ    : {lot_id: occ_rate}     for all other lots this period
    lot_locations     : {lot_id: (lat, lon)}   for all lots

    Returns
    -------
    final_price   : float — competitive price, clamped to [PRICE_MIN, PRICE_MAX]
    reroute_to    : str | None — lot_id of best rerouting target, or None
    nearby_detail : list[dict] — per-competitor details for explain()
    """
    base_price = model2.compute_price(
        occupancy_rate, queue_length, traffic_level, is_special_day, vehicle_weight
    )

    nearby = find_nearby(lat, lon, lot_locations, exclude_id=lot_id)

    nearby_detail = []
    for dist_km, cid in nearby:
        cprice = competitor_prices.get(cid, base_price)
        cocc   = competitor_occ.get(cid, 0.5)
        score  = _reroute_score(cocc, cprice, dist_km)
        nearby_detail.append({
            "lot_id":   cid,
            "dist_km":  round(dist_km, 3),
            "price":    round(cprice, 4),
            "occ_rate": round(cocc, 4),
            "reroute_score": round(score, 4),
        })

    reroute_to  = None
    final_price = base_price

    if nearby_detail:
        nearby_prices  = [n["price"]    for n in nearby_detail]
        nearby_occ     = [n["occ_rate"] for n in nearby_detail]
        avg_competitor = float(np.mean(nearby_prices))

        # ── Rerouting check ──────────────────────────────────────────────────
        # Triggered when this lot is at or above the occupancy threshold.
        # Among nearby lots: exclude completely full ones (hard safety rule),
        # then pick the highest-scoring alternative.
        if occupancy_rate >= M3_REROUTE_OCC_THRESHOLD:
            candidates = [
                n for n in nearby_detail
                if n["occ_rate"] < 1.0   # hard rule: never route to a full lot
            ]
            if candidates:
                best = max(candidates, key=lambda n: n["reroute_score"])
                reroute_to  = best["lot_id"]
                final_price = base_price * 0.95   # slight discount to retain borderline arrivals

        # ── Competitive price adjustment (only when no rerouting triggered) ──
        if reroute_to is None:
            if avg_competitor > base_price * 1.1:
                # Competitors significantly more expensive → we can charge a bit more
                adjustment  = min((avg_competitor - base_price) * 0.3, base_price * 0.2)
                final_price = base_price + adjustment
            elif avg_competitor < base_price * 0.9:
                # Competitors cheaper → reduce our price to stay competitive
                adjustment  = (base_price - avg_competitor) * 0.3
                final_price = base_price - adjustment

    final_price = float(np.clip(final_price, PRICE_MIN, PRICE_MAX))
    return final_price, reroute_to, nearby_detail


def explain(
    lot_id:           str,
    occupancy_rate:   float,
    queue_length:     float,
    traffic_level:    float,
    is_special_day:   int,
    vehicle_weight:   float,
    lat:              float,
    lon:              float,
    competitor_prices: dict,
    competitor_occ:    dict,
    lot_locations:     dict,
) -> dict:
    """Return price + full structured breakdown for LLM explanation."""
    price, reroute_to, nearby_detail = compute_price(
        lot_id, occupancy_rate, queue_length, traffic_level, is_special_day,
        vehicle_weight, lat, lon, competitor_prices, competitor_occ, lot_locations
    )
    m2_info = model2.explain(occupancy_rate, queue_length, traffic_level,
                             is_special_day, vehicle_weight)
    return {
        "model":           "Model 3 (Competitive)",
        "base_price_m2":   m2_info["final_price"],
        "final_price":     round(price, 4),
        "reroute_to":      reroute_to,
        "nearby_lots":     nearby_detail,
        "n_competitors":   len(nearby_detail),
        "avg_competitor_price": round(float(np.mean([n["price"] for n in nearby_detail])), 4)
                                 if nearby_detail else None,
        "m2_breakdown":    m2_info,
    }

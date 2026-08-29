"""
Recommendation Engine.

Completely separate from the pricing models.
Takes computed prices + lot states as inputs; applies user-preference
scoring to select the best lot.

Data flow:
    Model 3 prices (final_price per lot)
          +
    LotState (occupancy, queue, distance to user)
          +
    User preference (mode + radius)
          ↓
    RecommendationEngine
          ↓
    RankedResult with structured reason_codes
"""
import math
from dataclasses import dataclass, field
from typing import Literal, Optional
from backend.config.settings import (
    PRICE_MIN, PRICE_MAX, REC_MAX_RADIUS_KM,
    REC_W_PRICE, REC_W_AVAIL, REC_W_DIST, REC_W_QUEUE,
)
from backend.pricing.model3 import haversine_km


PreferenceMode = Literal["cheapest", "closest", "best_value", "most_available"]


@dataclass
class LotCandidate:
    """Flattened view of a lot needed by the recommendation engine."""
    lot_id:        str
    latitude:      float
    longitude:     float
    capacity:      int
    occupancy:     int
    occupancy_rate: float
    queue_length:  int
    final_price:   float    # Model 3 price
    model1_price:  float
    model2_price:  float
    reroute_to:    Optional[str] = None


@dataclass
class RankedLot:
    lot_id:        str
    score:         float
    rank:          int
    distance_m:    float
    final_price:   float
    model1_price:  float
    model2_price:  float
    occupancy_rate: float
    queue_length:  int
    availability_pct: float      # (1 - occ_rate) * 100
    reason_codes:  list[str] = field(default_factory=list)
    score_breakdown: dict = field(default_factory=dict)


def _score_best_value(
    candidate: LotCandidate,
    dist_km:   float,
    max_dist:  float,
) -> tuple[float, dict]:
    """
    Balanced scoring across price, availability, distance, queue.

    Returns (score, breakdown_dict) where score ∈ [0, 1].
    """
    # Each sub-score ∈ [0, 1], higher = better
    s_price = (PRICE_MAX - candidate.final_price) / (PRICE_MAX - PRICE_MIN)
    s_avail = 1.0 - candidate.occupancy_rate
    s_dist  = 1.0 - min(dist_km / max(max_dist, 0.001), 1.0)
    s_queue = 1.0 - min(candidate.queue_length / 15.0, 1.0)  # max queue ≈ 15 in dataset

    score = (
        REC_W_PRICE * s_price +
        REC_W_AVAIL * s_avail +
        REC_W_DIST  * s_dist  +
        REC_W_QUEUE * s_queue
    )
    breakdown = {
        "price_score":        round(s_price, 4),
        "availability_score": round(s_avail, 4),
        "distance_score":     round(s_dist,  4),
        "queue_score":        round(s_queue, 4),
        "weights": {
            "price": REC_W_PRICE,
            "availability": REC_W_AVAIL,
            "distance": REC_W_DIST,
            "queue": REC_W_QUEUE,
        },
    }
    return score, breakdown


def _reason_codes(candidate: LotCandidate, dist_km: float, score_bd: dict) -> list[str]:
    """Derive human-readable reason codes from lot state (for LLM to explain)."""
    codes = []
    occ = candidate.occupancy_rate
    if occ < 0.4:
        codes.append("low_occupancy")
    elif occ < 0.7:
        codes.append("moderate_occupancy")
    elif occ < 0.9:
        codes.append("high_occupancy")
    else:
        codes.append("near_capacity")

    if candidate.final_price <= PRICE_MIN * 1.2:
        codes.append("very_cheap")
    elif candidate.final_price <= (PRICE_MIN + PRICE_MAX) / 2:
        codes.append("competitive_price")
    elif candidate.final_price >= PRICE_MAX * 0.85:
        codes.append("expensive")

    if dist_km <= 0.3:
        codes.append("very_close")
    elif dist_km <= 1.0:
        codes.append("short_distance")
    elif dist_km <= 2.5:
        codes.append("moderate_distance")
    else:
        codes.append("far")

    if candidate.queue_length == 0:
        codes.append("no_queue")
    elif candidate.queue_length <= 3:
        codes.append("short_queue")
    elif candidate.queue_length >= 8:
        codes.append("long_queue")

    return codes


def rank(
    candidates:   list[LotCandidate],
    user_lat:     float,
    user_lon:     float,
    mode:         PreferenceMode = "best_value",
    radius_km:    float = REC_MAX_RADIUS_KM,
) -> list[RankedLot]:
    """
    Rank all lots by user preference mode.

    Hard rules applied before scoring:
      - Lot must be within radius_km of the user
      - Lot must not be at 100% occupancy (no capacity)

    Modes:
      cheapest       → minimise final_price
      closest        → minimise distance
      most_available → maximise (1 - occ_rate)
      best_value     → weighted score (price + availability + distance + queue)

    Returns list of RankedLot sorted best-first.
    """
    # Filter: within radius, not completely full
    eligible = []
    for c in candidates:
        dist_km = haversine_km(user_lat, user_lon, c.latitude, c.longitude)
        if dist_km > radius_km:
            continue
        if c.occupancy_rate >= 1.0:
            continue
        eligible.append((dist_km, c))

    if not eligible:
        return []

    max_dist = max(d for d, _ in eligible)

    ranked = []
    for dist_km, c in eligible:
        if mode == "cheapest":
            score = (PRICE_MAX - c.final_price) / (PRICE_MAX - PRICE_MIN)
            breakdown = {"price": c.final_price, "note": "ranked by price ascending"}
        elif mode == "closest":
            score = 1.0 - dist_km / max(max_dist, 0.001)
            breakdown = {"distance_km": round(dist_km, 3), "note": "ranked by distance ascending"}
        elif mode == "most_available":
            score = 1.0 - c.occupancy_rate
            breakdown = {"occupancy_rate": c.occupancy_rate, "note": "ranked by availability descending"}
        else:  # best_value (default)
            score, breakdown = _score_best_value(c, dist_km, max_dist)

        reason_codes = _reason_codes(c, dist_km, breakdown)

        ranked.append(RankedLot(
            lot_id          = c.lot_id,
            score           = round(score, 4),
            rank            = 0,   # assigned below
            distance_m      = round(dist_km * 1000, 1),
            final_price     = c.final_price,
            model1_price    = c.model1_price,
            model2_price    = c.model2_price,
            occupancy_rate  = round(c.occupancy_rate, 4),
            queue_length    = c.queue_length,
            availability_pct= round((1.0 - c.occupancy_rate) * 100, 1),
            reason_codes    = reason_codes,
            score_breakdown = breakdown,
        ))

    ranked.sort(key=lambda r: -r.score)
    for i, r in enumerate(ranked):
        r.rank = i + 1

    return ranked


def recommend(
    candidates: list[LotCandidate],
    user_lat:   float,
    user_lon:   float,
    mode:       PreferenceMode = "best_value",
    radius_km:  float = REC_MAX_RADIUS_KM,
) -> Optional[RankedLot]:
    """Return the single best lot, or None if no eligible candidates."""
    ranked = rank(candidates, user_lat, user_lon, mode, radius_km)
    return ranked[0] if ranked else None

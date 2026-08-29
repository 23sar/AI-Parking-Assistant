"""Model 2 — Demand-Based Pricing."""
import numpy as np
from backend.config.settings import (
    BASE_PRICE, PRICE_MIN, PRICE_MAX,
    M2_ALPHA_D, M2_BETA_D, M2_GAMMA_D, M2_DELTA_D, M2_EPS_D,
    M2_LAMBDA, M2_DEMAND_MIN, M2_DEMAND_MAX,
)


def compute_demand(
    occupancy_rate: float,
    queue_length:   float,
    traffic_level:  float,   # 0=low, 1=average, 2=high (numeric)
    is_special_day: int,
    vehicle_weight: float,
) -> float:
    """
    Raw demand score.

    Formula:
        Demand = α*OccRate + β*Queue − γ*Traffic + δ*SpecialDay + ε*VehicleWeight

    Signs explained:
        α, β, δ, ε > 0  — these factors increase demand.
        γ > 0 but subtracted — high traffic reduces demand (drivers avoid congested areas).
    """
    return (
        M2_ALPHA_D * occupancy_rate
        + M2_BETA_D  * queue_length
        - M2_GAMMA_D * traffic_level
        + M2_DELTA_D * is_special_day
        + M2_EPS_D   * vehicle_weight
    )


def normalize_demand(raw: float) -> float:
    """
    Clip and normalize raw demand to [0, 1] using empirical dataset bounds.
    Then center to [-0.5, 0.5] so that average demand returns BASE_PRICE.
    """
    clipped     = np.clip(raw, M2_DEMAND_MIN, M2_DEMAND_MAX)
    normalized  = (clipped - M2_DEMAND_MIN) / (M2_DEMAND_MAX - M2_DEMAND_MIN)
    return float(normalized)


def compute_price(
    occupancy_rate: float,
    queue_length:   float,
    traffic_level:  float,
    is_special_day: int,
    vehicle_weight: float,
) -> float:
    """
    Demand-based price.

    Formula:
        norm_demand ∈ [0, 1]
        centered    = norm_demand - 0.5   ∈ [-0.5, 0.5]
        Price       = BASE_PRICE × (1 + λ × centered × 2)
                    ∈ [BASE × 0.5, BASE × 1.5]
    Then clamped to [PRICE_MIN, PRICE_MAX].
    """
    raw      = compute_demand(occupancy_rate, queue_length, traffic_level,
                              is_special_day, vehicle_weight)
    norm     = normalize_demand(raw)
    centered = norm - 0.5
    price    = BASE_PRICE * (1 + M2_LAMBDA * centered * 2)
    return float(np.clip(price, PRICE_MIN, PRICE_MAX))


def explain(
    occupancy_rate: float,
    queue_length:   float,
    traffic_level:  float,
    is_special_day: int,
    vehicle_weight: float,
) -> dict:
    """Return price + structured breakdown for LLM explanation."""
    raw   = compute_demand(occupancy_rate, queue_length, traffic_level,
                           is_special_day, vehicle_weight)
    norm  = normalize_demand(raw)
    price = compute_price(occupancy_rate, queue_length, traffic_level,
                          is_special_day, vehicle_weight)

    components = {
        "occupancy_contribution":  round(M2_ALPHA_D * occupancy_rate, 4),
        "queue_contribution":      round(M2_BETA_D  * queue_length,   4),
        "traffic_contribution":    round(-M2_GAMMA_D * traffic_level,  4),
        "special_day_contribution":round(M2_DELTA_D * is_special_day, 4),
        "vehicle_contribution":    round(M2_EPS_D   * vehicle_weight,  4),
    }
    dominant = max(components, key=lambda k: abs(components[k]))

    return {
        "model":            "Model 2 (Demand-Based)",
        "raw_demand":       round(raw, 4),
        "normalized_demand":round(norm, 4),
        "final_price":      round(price, 4),
        "components":       components,
        "dominant_factor":  dominant,
        "drivers": {
            "occupancy_rate":  round(occupancy_rate, 4),
            "queue_length":    round(queue_length,   4),
            "traffic_level":   traffic_level,
            "is_special_day":  is_special_day,
            "vehicle_weight":  vehicle_weight,
        },
    }

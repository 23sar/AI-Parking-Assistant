"""Model 1 — Baseline Linear Pricing (stateless)."""
import numpy as np
from backend.config.settings import BASE_PRICE, PRICE_MIN, PRICE_MAX, M1_ALPHA


def compute_price(occupancy_rate: float) -> float:
    """
    Stateless linear model.

    Formula:
        Price = BASE_PRICE + ALPHA × occupancy_rate

    Note: 'stateless' means each call is independent — price is not carried
    forward from the prior timestep. The assignment's recursive notation
    Price_{t+1} = Price_t + α*(Occ/Cap) reduces to this when Price_t = BASE_PRICE.

    Parameters
    ----------
    occupancy_rate : float
        Fraction of capacity currently used. Expected in [0, 1].
        Values > 1 are accepted and clamped by np.clip on output.

    Returns
    -------
    float
        Price in [PRICE_MIN, PRICE_MAX].
    """
    price = BASE_PRICE + M1_ALPHA * occupancy_rate
    return float(np.clip(price, PRICE_MIN, PRICE_MAX))


def explain(occupancy_rate: float) -> dict:
    """
    Return the price and a human-readable breakdown for LLM explanation.
    """
    raw_price = BASE_PRICE + M1_ALPHA * occupancy_rate
    clamped   = float(np.clip(raw_price, PRICE_MIN, PRICE_MAX))
    return {
        "model":         "Model 1 (Baseline Linear)",
        "formula":       f"${BASE_PRICE:.2f} + {M1_ALPHA:.1f} × {occupancy_rate:.3f}",
        "raw_price":     round(raw_price, 4),
        "final_price":   round(clamped, 4),
        "clamped":       raw_price != clamped,
        "drivers": {
            "occupancy_rate": round(occupancy_rate, 4),
        },
    }

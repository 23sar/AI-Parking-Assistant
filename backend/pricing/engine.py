"""
Unified Pricing Engine.

Entry point for all three pricing models.  Given a LotState,
returns a PricingResult with prices from all three models plus
the competitive analysis (nearby lots, rerouting suggestion).
"""
from dataclasses import dataclass, field
from typing import Optional
from backend.pricing import model1, model2, model3
from backend.config.settings import VEHICLE_WEIGHTS, TRAFFIC_LEVELS


@dataclass
class LotState:
    """Current state of a single parking lot at one timestep."""
    lot_id:          str
    capacity:        int
    occupancy:       int
    queue_length:    int
    traffic:         str    # "low" | "average" | "high"
    vehicle_type:    str    # "car" | "bike" | "truck" | "cycle"
    is_special_day:  int    # 0 or 1
    latitude:        float
    longitude:       float

    # Derived — set by engine
    occupancy_rate:   float = 0.0
    traffic_level:    float = 0.0
    vehicle_weight:   float = 1.0

    def __post_init__(self):
        # Clamp occupancy rate to [0, 1] — 241 dataset rows exceed capacity
        self.occupancy_rate  = min(self.occupancy / max(self.capacity, 1), 1.0)
        self.traffic_level   = float(TRAFFIC_LEVELS.get(self.traffic, 1))
        self.vehicle_weight  = VEHICLE_WEIGHTS.get(self.vehicle_type, 1.0)


@dataclass
class PricingResult:
    """Output of the pricing engine for a single lot."""
    lot_id:        str
    model1_price:  float
    model2_price:  float
    model3_price:  float
    final_price:   float           # = model3_price (most complete model)
    reroute_to:    Optional[str]   # lot_id of rerouting target, or None
    nearby_lots:   list[dict] = field(default_factory=list)
    # Explanations for LLM
    m1_explain:    dict = field(default_factory=dict)
    m2_explain:    dict = field(default_factory=dict)
    m3_explain:    dict = field(default_factory=dict)


def compute(
    state: LotState,
    all_states: list["LotState"],
) -> PricingResult:
    """
    Compute prices for a single lot given the state of all lots.

    Parameters
    ----------
    state      : current state of the lot to price
    all_states : current state of ALL lots (needed for competitor context in M3)

    Returns
    -------
    PricingResult with M1/M2/M3 prices and rerouting information.
    """
    # Build competitor lookup tables from all_states
    competitor_prices: dict[str, float] = {}
    competitor_occ:    dict[str, float] = {}
    lot_locations:     dict[str, tuple[float, float]] = {}

    for s in all_states:
        m2_p = model2.compute_price(
            s.occupancy_rate, s.queue_length, s.traffic_level,
            s.is_special_day, s.vehicle_weight,
        )
        competitor_prices[s.lot_id] = m2_p
        competitor_occ[s.lot_id]    = s.occupancy_rate
        lot_locations[s.lot_id]     = (s.latitude, s.longitude)

    # Model 1
    m1_price = model1.compute_price(state.occupancy_rate)
    m1_exp   = model1.explain(state.occupancy_rate)

    # Model 2
    m2_price = model2.compute_price(
        state.occupancy_rate, state.queue_length, state.traffic_level,
        state.is_special_day, state.vehicle_weight,
    )
    m2_exp = model2.explain(
        state.occupancy_rate, state.queue_length, state.traffic_level,
        state.is_special_day, state.vehicle_weight,
    )

    # Model 3
    m3_price, reroute_to, nearby_detail = model3.compute_price(
        lot_id            = state.lot_id,
        occupancy_rate    = state.occupancy_rate,
        queue_length      = state.queue_length,
        traffic_level     = state.traffic_level,
        is_special_day    = state.is_special_day,
        vehicle_weight    = state.vehicle_weight,
        lat               = state.latitude,
        lon               = state.longitude,
        competitor_prices = competitor_prices,
        competitor_occ    = competitor_occ,
        lot_locations     = lot_locations,
    )
    m3_exp = model3.explain(
        lot_id            = state.lot_id,
        occupancy_rate    = state.occupancy_rate,
        queue_length      = state.queue_length,
        traffic_level     = state.traffic_level,
        is_special_day    = state.is_special_day,
        vehicle_weight    = state.vehicle_weight,
        lat               = state.latitude,
        lon               = state.longitude,
        competitor_prices = competitor_prices,
        competitor_occ    = competitor_occ,
        lot_locations     = lot_locations,
    )

    return PricingResult(
        lot_id       = state.lot_id,
        model1_price = m1_price,
        model2_price = m2_price,
        model3_price = m3_price,
        final_price  = m3_price,
        reroute_to   = reroute_to,
        nearby_lots  = nearby_detail,
        m1_explain   = m1_exp,
        m2_explain   = m2_exp,
        m3_explain   = m3_exp,
    )


def compute_all(all_states: list[LotState]) -> dict[str, PricingResult]:
    """
    Compute pricing for every lot simultaneously.
    Returns {lot_id: PricingResult}.
    """
    return {s.lot_id: compute(s, all_states) for s in all_states}

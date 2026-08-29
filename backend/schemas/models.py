"""
Pydantic response schemas for all API endpoints.
These are the contracts the frontend and LLM tools consume.
"""
from pydantic import BaseModel
from typing import Optional


# ─── Lot / State ──────────────────────────────────────────────────────────────

class LotStatusResponse(BaseModel):
    lot_id:          str
    capacity:        int
    occupancy:       int
    occupancy_rate:  float
    queue_length:    int
    traffic:         str
    vehicle_type:    str
    is_special_day:  int
    latitude:        float
    longitude:       float
    model1_price:    float
    model2_price:    float
    model3_price:    float
    final_price:     float
    reroute_to:      Optional[str]
    nearby_lots:     list[dict]
    updated_at:      str


class LotListResponse(BaseModel):
    lots:  list[LotStatusResponse]
    count: int


# ─── Pricing ──────────────────────────────────────────────────────────────────

class PricingResponse(BaseModel):
    lot_id:        str
    model1_price:  float
    model2_price:  float
    model3_price:  float
    final_price:   float
    occupancy:     int
    capacity:      int
    queue:         int
    reroute_to:    Optional[str]
    updated_at:    str


class PriceExplainResponse(BaseModel):
    lot_id:    str
    model1:    dict
    model2:    dict
    model3:    dict


# ─── Recommendation ───────────────────────────────────────────────────────────

class RecommendationRequest(BaseModel):
    latitude:  float
    longitude: float
    mode:      str = "best_value"    # cheapest | closest | best_value | most_available
    radius_km: float = 5.0


class RankedLotResponse(BaseModel):
    lot_id:           str
    rank:             int
    score:            float
    distance_m:       float
    final_price:      float
    model1_price:     float
    model2_price:     float
    occupancy_rate:   float
    queue_length:     int
    availability_pct: float
    reason_codes:     list[str]
    score_breakdown:  dict


class RecommendationResponse(BaseModel):
    mode:            str
    radius_km:       float
    recommended:     Optional[RankedLotResponse]
    all_ranked:      list[RankedLotResponse]
    total_eligible:  int


# ─── Comparison ───────────────────────────────────────────────────────────────

class CompareRequest(BaseModel):
    lot_ids: list[str]


class CompareResponse(BaseModel):
    lots: list[LotStatusResponse]


# ─── Assistant ────────────────────────────────────────────────────────────────

class AssistantMessage(BaseModel):
    role:    str     # "user" | "assistant"
    content: str


class AssistantRequest(BaseModel):
    messages:    list[AssistantMessage]
    user_lat:    Optional[float] = None
    user_lon:    Optional[float] = None
    radius_km:   float = 5.0


class AssistantResponse(BaseModel):
    reply:      str
    tool_calls: list[dict] = []
    provider:   str
    model:      str

"""
Pricing API routes.
GET /api/pricing/{lot_id}         — current prices (all 3 models)
GET /api/pricing/{lot_id}/explain — full breakdown for LLM explanation
"""
from fastapi import APIRouter, HTTPException
from backend.services.state_manager import state_manager
from backend.schemas.models import PricingResponse, PriceExplainResponse

router = APIRouter(prefix="/api/pricing", tags=["pricing"])


@router.get("/{lot_id}", response_model=PricingResponse)
def get_pricing(lot_id: str):
    snap = state_manager.get_lot(lot_id)
    if not snap:
        raise HTTPException(404, f"Lot '{lot_id}' not found.")
    return PricingResponse(
        lot_id       = snap.lot_id,
        model1_price = snap.model1_price,
        model2_price = snap.model2_price,
        model3_price = snap.model3_price,
        final_price  = snap.final_price,
        occupancy    = snap.occupancy,
        capacity     = snap.capacity,
        queue        = snap.queue_length,
        reroute_to   = snap.reroute_to,
        updated_at   = snap.updated_at,
    )


@router.get("/{lot_id}/explain", response_model=PriceExplainResponse)
def explain_pricing(lot_id: str):
    """
    Return structured explanation of why this lot has its current price.
    Includes demand component breakdown and competitor context.
    Suitable for the LLM to use as context.
    """
    explanation = state_manager.get_pricing_explanation(lot_id)
    if not explanation:
        raise HTTPException(404, f"Lot '{lot_id}' not found.")
    return PriceExplainResponse(**explanation)

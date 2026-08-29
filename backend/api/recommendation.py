"""
Recommendation and comparison API routes.
POST /api/recommendation  — ranked lot list
POST /api/compare         — side-by-side lot comparison
"""
from fastapi import APIRouter, HTTPException
from backend.services.state_manager import state_manager
from backend.recommendation.engine import LotCandidate, rank, recommend
from backend.schemas.models import (
    RecommendationRequest, RecommendationResponse, RankedLotResponse,
    CompareRequest, CompareResponse,
)

router = APIRouter(tags=["recommendation"])


def _snap_to_candidate(snap) -> LotCandidate:
    return LotCandidate(
        lot_id         = snap.lot_id,
        latitude       = snap.latitude,
        longitude      = snap.longitude,
        capacity       = snap.capacity,
        occupancy      = snap.occupancy,
        occupancy_rate = snap.occupancy_rate,
        queue_length   = snap.queue_length,
        final_price    = snap.final_price,
        model1_price   = snap.model1_price,
        model2_price   = snap.model2_price,
        reroute_to     = snap.reroute_to,
    )


def _ranked_to_response(r) -> RankedLotResponse:
    return RankedLotResponse(
        lot_id           = r.lot_id,
        rank             = r.rank,
        score            = r.score,
        distance_m       = r.distance_m,
        final_price      = r.final_price,
        model1_price     = r.model1_price,
        model2_price     = r.model2_price,
        occupancy_rate   = r.occupancy_rate,
        queue_length     = r.queue_length,
        availability_pct = r.availability_pct,
        reason_codes     = r.reason_codes,
        score_breakdown  = r.score_breakdown,
    )


@router.post("/api/recommendation", response_model=RecommendationResponse)
def get_recommendation(req: RecommendationRequest):
    """
    Rank parking lots by user preference.
    The recommendation engine is completely separate from the pricing models —
    it uses Model 3 prices as inputs and applies user-preference scoring.
    """
    snaps = state_manager.get_all()
    if not snaps:
        raise HTTPException(503, "State not initialised.")

    candidates = [_snap_to_candidate(s) for s in snaps]
    ranked     = rank(candidates, req.latitude, req.longitude, req.mode, req.radius_km)

    return RecommendationResponse(
        mode           = req.mode,
        radius_km      = req.radius_km,
        recommended    = _ranked_to_response(ranked[0]) if ranked else None,
        all_ranked     = [_ranked_to_response(r) for r in ranked],
        total_eligible = len(ranked),
    )


@router.post("/api/compare", response_model=CompareResponse)
def compare_lots(req: CompareRequest):
    """Return current status of multiple lots for side-by-side comparison."""
    if len(req.lot_ids) < 2:
        raise HTTPException(400, "Provide at least 2 lot IDs to compare.")
    if len(req.lot_ids) > 6:
        raise HTTPException(400, "Maximum 6 lots per comparison.")

    from backend.schemas.models import LotStatusResponse
    results = []
    for lid in req.lot_ids:
        snap = state_manager.get_lot(lid)
        if not snap:
            raise HTTPException(404, f"Lot '{lid}' not found.")
        results.append(LotStatusResponse(**snap.to_dict()))

    return CompareResponse(lots=results)

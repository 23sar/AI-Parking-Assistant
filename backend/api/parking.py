"""
Parking lot API routes.
GET /api/parking/lots          — all lots
GET /api/parking/lots/{lot_id} — single lot
"""
from fastapi import APIRouter, HTTPException
from backend.services.state_manager import state_manager
from backend.schemas.models import LotStatusResponse, LotListResponse

router = APIRouter(prefix="/api/parking", tags=["parking"])


def _snap_to_response(snap) -> LotStatusResponse:
    return LotStatusResponse(**snap.to_dict())


@router.get("/lots", response_model=LotListResponse)
def get_all_lots():
    """Return current state of all 14 parking lots."""
    snaps = state_manager.get_all()
    if not snaps:
        raise HTTPException(503, "Parking state not yet initialised. Try again shortly.")
    return LotListResponse(
        lots  = [_snap_to_response(s) for s in snaps],
        count = len(snaps),
    )


@router.get("/lots/{lot_id}", response_model=LotStatusResponse)
def get_lot(lot_id: str):
    """Return current state of a specific lot."""
    snap = state_manager.get_lot(lot_id)
    if not snap:
        raise HTTPException(404, f"Lot '{lot_id}' not found.")
    return _snap_to_response(snap)

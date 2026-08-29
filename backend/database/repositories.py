"""
Database repositories.

Data access layer: writes pricing snapshots and rerouting events
to MySQL after each StateManager update.
"""
import logging
from datetime import datetime
from sqlalchemy.orm import Session
from backend.database.models import ParkingState, PricingHistory, ReroutingEvent
from backend.database.connection import get_db

logger = logging.getLogger(__name__)


def save_parking_state(lot_id: str, state: dict, recorded_at: datetime):
    """Persist a single lot's state snapshot to parking_states."""
    try:
        with get_db() as db:
            db.add(ParkingState(
                lot_id         = lot_id,
                occupancy      = state.get('occupancy', 0),
                occupancy_rate = state.get('occupancy_rate', 0.0),
                queue_length   = state.get('queue_length', 0),
                traffic        = state.get('traffic', 'average'),
                vehicle_type   = state.get('vehicle_type', 'car'),
                is_special_day = bool(state.get('is_special_day', 0)),
                recorded_at    = recorded_at,
            ))
    except Exception as e:
        logger.debug(f"save_parking_state failed ({lot_id}): {e}")


def save_pricing(lot_id: str, m1: float, m2: float, m3: float, recorded_at: datetime):
    """Persist all three model prices for a lot."""
    try:
        with get_db() as db:
            db.add(PricingHistory(
                lot_id       = lot_id,
                model1_price = m1,
                model2_price = m2,
                model3_price = m3,
                final_price  = m3,
                recorded_at  = recorded_at,
            ))
    except Exception as e:
        logger.debug(f"save_pricing failed ({lot_id}): {e}")


def save_rerouting_event(
    source_lot_id:   str,
    target_lot_id:   str,
    source_occ:      float,
    source_price:    float,
    target_price:    float,
    target_occ:      float,
    reroute_score:   float,
    recorded_at:     datetime,
):
    """Persist a rerouting event emitted by Model 3."""
    try:
        with get_db() as db:
            db.add(ReroutingEvent(
                source_lot_id  = source_lot_id,
                target_lot_id  = target_lot_id,
                source_occ_rate= source_occ,
                source_price   = source_price,
                target_price   = target_price,
                target_occ_rate= target_occ,
                reroute_score  = reroute_score,
                recorded_at    = recorded_at,
            ))
    except Exception as e:
        logger.debug(f"save_rerouting_event failed ({source_lot_id}->{target_lot_id}): {e}")


def get_pricing_history(lot_id: str, limit: int = 100) -> list[dict]:
    """Return the last N pricing records for a lot, newest first."""
    try:
        with get_db() as db:
            rows = (
                db.query(PricingHistory)
                .filter_by(lot_id=lot_id)
                .order_by(PricingHistory.recorded_at.desc())
                .limit(limit)
                .all()
            )
            return [
                {
                    'recorded_at':  r.recorded_at.isoformat(),
                    'model1_price': r.model1_price,
                    'model2_price': r.model2_price,
                    'model3_price': r.model3_price,
                    'final_price':  r.final_price,
                }
                for r in rows
            ]
    except Exception as e:
        logger.debug(f"get_pricing_history failed ({lot_id}): {e}")
        return []

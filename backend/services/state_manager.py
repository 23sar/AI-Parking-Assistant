"""
State Manager.

Central in-memory store for the current state of all parking lots.
Updated by the Pathway streaming pipeline; read by the FastAPI endpoints.

Flow:
    Pathway streaming runner
          ↓
    StateManager.update_state()
          ↓
    FastAPI /api/* endpoints read from StateManager
          ↓
    WebSocket broadcast on every state change (real event, not heartbeat)
"""
import asyncio
import threading
from dataclasses import dataclass, field, asdict
from datetime import datetime
from typing import Optional, Callable
from backend.pricing.engine import LotState, PricingResult, compute_all
from backend.config.settings import VEHICLE_WEIGHTS, TRAFFIC_LEVELS


@dataclass
class ParkingLotSnapshot:
    """Complete current snapshot of a lot — state + all three prices."""
    lot_id:         str
    capacity:       int
    occupancy:      int
    occupancy_rate: float
    queue_length:   int
    traffic:        str
    vehicle_type:   str
    is_special_day: int
    latitude:       float
    longitude:      float

    model1_price:   float
    model2_price:   float
    model3_price:   float
    final_price:    float
    reroute_to:     Optional[str]
    nearby_lots:    list[dict]

    updated_at:     str   # ISO timestamp

    def to_dict(self) -> dict:
        return asdict(self)


class StateManager:
    """
    Thread-safe in-memory state store for all parking lots.

    Pathway runs in a background thread; FastAPI reads state from here.
    WebSocket subscribers are notified whenever state is updated.
    """

    def __init__(self):
        self._lock:       threading.Lock = threading.Lock()
        self._snapshots:  dict[str, ParkingLotSnapshot] = {}
        self._callbacks:  list[Callable] = []   # WebSocket broadcast callbacks
        self._loop:       Optional[asyncio.AbstractEventLoop] = None

    def set_event_loop(self, loop: asyncio.AbstractEventLoop):
        """Register the asyncio event loop for thread-safe WS broadcasts."""
        self._loop = loop

    def register_callback(self, cb: Callable):
        """Register a callback to be invoked on every state update."""
        with self._lock:
            self._callbacks.append(cb)

    def unregister_callback(self, cb: Callable):
        with self._lock:
            self._callbacks = [c for c in self._callbacks if c is not cb]

    def update_state(self, raw_records: list[dict]):
        """
        Receive a batch of raw parking records (from Pathway), compute prices,
        update snapshots, and broadcast to WebSocket subscribers.

        raw_records: list of dicts with keys matching dataset.csv columns
                     (Occupancy, Capacity, VehicleType, TrafficConditionNearby, etc.)
        """
        # Build LotState objects
        lot_states = []
        for r in raw_records:
            try:
                ls = LotState(
                    lot_id         = r["SystemCodeNumber"],
                    capacity       = int(r["Capacity"]),
                    occupancy      = int(r["Occupancy"]),
                    queue_length   = int(r.get("QueueLength", 0)),
                    traffic        = r.get("TrafficConditionNearby", "average"),
                    vehicle_type   = r.get("VehicleType", "car"),
                    is_special_day = int(r.get("IsSpecialDay", 0)),
                    latitude       = float(r["Latitude"]),
                    longitude      = float(r["Longitude"]),
                )
                lot_states.append(ls)
            except (KeyError, ValueError):
                continue

        if not lot_states:
            return

        # Compute prices for all lots simultaneously
        pricing: dict[str, PricingResult] = compute_all(lot_states)

        now = datetime.utcnow().isoformat() + "Z"

        with self._lock:
            for ls in lot_states:
                pr = pricing[ls.lot_id]
                snap = ParkingLotSnapshot(
                    lot_id         = ls.lot_id,
                    capacity       = ls.capacity,
                    occupancy      = ls.occupancy,
                    occupancy_rate = round(ls.occupancy_rate, 4),
                    queue_length   = ls.queue_length,
                    traffic        = ls.traffic,
                    vehicle_type   = ls.vehicle_type,
                    is_special_day = ls.is_special_day,
                    latitude       = ls.latitude,
                    longitude      = ls.longitude,
                    model1_price   = round(pr.model1_price, 4),
                    model2_price   = round(pr.model2_price, 4),
                    model3_price   = round(pr.model3_price, 4),
                    final_price    = round(pr.final_price, 4),
                    reroute_to     = pr.reroute_to,
                    nearby_lots    = pr.nearby_lots,
                    updated_at     = now,
                )
                self._snapshots[ls.lot_id] = snap

        # Notify WebSocket subscribers on the asyncio event loop
        self._broadcast(now)

    def _broadcast(self, timestamp: str):
        """Fire registered callbacks (runs from Pathway thread → asyncio loop)."""
        if not self._callbacks or not self._loop:
            return
        payload = {"type": "state_update", "timestamp": timestamp,
                   "lots": [s.to_dict() for s in self._snapshots.values()]}
        for cb in self._callbacks:
            if asyncio.iscoroutinefunction(cb):
                asyncio.run_coroutine_threadsafe(cb(payload), self._loop)
            else:
                cb(payload)

    # ── Read accessors ────────────────────────────────────────────────────────

    def get_all(self) -> list[ParkingLotSnapshot]:
        with self._lock:
            return list(self._snapshots.values())

    def get_lot(self, lot_id: str) -> Optional[ParkingLotSnapshot]:
        with self._lock:
            return self._snapshots.get(lot_id)

    def get_lot_ids(self) -> list[str]:
        with self._lock:
            return list(self._snapshots.keys())

    def is_ready(self) -> bool:
        """True once at least one state update has been processed."""
        with self._lock:
            return bool(self._snapshots)

    def get_pricing_explanation(self, lot_id: str) -> Optional[dict]:
        """
        Return the full pricing explanation for a lot, suitable for LLM use.
        Recomputes explain() on the current snapshot — always fresh.
        """
        snap = self.get_lot(lot_id)
        if not snap:
            return None
        all_snaps = self.get_all()
        all_states = [
            LotState(
                lot_id         = s.lot_id,
                capacity       = s.capacity,
                occupancy      = s.occupancy,
                queue_length   = s.queue_length,
                traffic        = s.traffic,
                vehicle_type   = s.vehicle_type,
                is_special_day = s.is_special_day,
                latitude       = s.latitude,
                longitude      = s.longitude,
            )
            for s in all_snaps
        ]
        from backend.pricing import model1, model2, model3
        ls = next((s for s in all_states if s.lot_id == lot_id), None)
        if not ls:
            return None

        competitor_prices = {s.lot_id: s.model2_price for s in all_snaps}
        competitor_occ    = {s.lot_id: s.occupancy_rate for s in all_snaps}
        lot_locations     = {s.lot_id: (s.latitude, s.longitude) for s in all_snaps}

        return {
            "lot_id":    lot_id,
            "model1":    model1.explain(ls.occupancy_rate),
            "model2":    model2.explain(ls.occupancy_rate, ls.queue_length, ls.traffic_level,
                                        ls.is_special_day, ls.vehicle_weight),
            "model3":    model3.explain(lot_id, ls.occupancy_rate, ls.queue_length,
                                        ls.traffic_level, ls.is_special_day, ls.vehicle_weight,
                                        ls.latitude, ls.longitude,
                                        competitor_prices, competitor_occ, lot_locations),
        }


# Singleton instance shared across the application
state_manager = StateManager()

"""
FastAPI Application Entry Point.

Architecture summary:
    dataset.csv
         │
    Pathway/pandas (background thread)
         │
    StateManager (in-memory, thread-safe)
         ├── REST endpoints (FastAPI)
         ├── WebSocket (real state push on every Pathway emit)
         └── MySQL persistence (pricing_history, rerouting_events)
         │
    LLM Adapter (Gemini / Groq / OpenRouter, swappable via LLM_PROVIDER)
         │
    React Frontend
"""
import asyncio
import json
import logging
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from backend.config.settings import API_HOST, API_PORT, CORS_ORIGINS
from backend.services.state_manager import state_manager
from backend.streaming.pathway_runner import start_streaming
from backend.database.connection import init_db, check_connection
from backend.services.data_loader import load_and_seed

# ── Routers ───────────────────────────────────────────────────────────────────
from backend.api.parking        import router as parking_router
from backend.api.pricing        import router as pricing_router
from backend.api.recommendation import router as recommendation_router
from backend.api.assistant      import router as assistant_router

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# ─── WebSocket connection manager ─────────────────────────────────────────────

class WSConnectionManager:
    """
    Manages active WebSocket connections.
    Broadcasts are triggered by StateManager on every real Pathway state emit —
    NOT on a timer or heartbeat.
    """
    def __init__(self):
        self.active: list[WebSocket] = []

    async def connect(self, ws: WebSocket):
        await ws.accept()
        self.active.append(ws)
        logger.info(f"WS client connected. Total: {len(self.active)}")

    def disconnect(self, ws: WebSocket):
        self.active = [w for w in self.active if w != ws]
        logger.info(f"WS client disconnected. Total: {len(self.active)}")

    async def broadcast(self, payload: dict):
        """Send payload to all active WebSocket clients."""
        if not self.active:
            return
        data = json.dumps(payload, default=str)
        dead = []
        for ws in self.active:
            try:
                await ws.send_text(data)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(ws)


ws_manager = WSConnectionManager()


# ─── App lifespan ─────────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Start-up
    logger.info("Starting SmartPark backend...")

    # Capture the asyncio loop so the Pathway thread can schedule WS broadcasts
    loop = asyncio.get_event_loop()
    state_manager.set_event_loop(loop)

    # Register StateManager → WebSocket broadcast callback
    async def _on_state_update(payload: dict):
        await ws_manager.broadcast(payload)

    state_manager.register_callback(_on_state_update)

    # Init DB (non-fatal if MySQL is unavailable)
    _db_ok = check_connection()
    if _db_ok:
        init_db()
        logger.info("MySQL connected and tables verified.")
    else:
        logger.warning("MySQL unavailable — persistence disabled. App continues in memory-only mode.")

    # Seed initial state from dataset.csv so app is ready before Pathway replay finishes
    load_and_seed()

    # Start streaming pipeline (auto-detects Pathway vs pandas simulation)
    start_streaming()
    logger.info("Streaming pipeline started.")

    yield

    # Shutdown
    state_manager.unregister_callback(_on_state_update)
    logger.info("SmartPark backend shutting down.")


# ─── App ─────────────────────────────────────────────────────────────────────

app = FastAPI(
    title       = "SmartPark API",
    description = "Dynamic Pricing & AI Parking Assistant",
    version     = "1.0.0",
    lifespan    = lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins     = CORS_ORIGINS,
    allow_credentials = True,
    allow_methods     = ["*"],
    allow_headers     = ["*"],
)

app.include_router(parking_router)
app.include_router(pricing_router)
app.include_router(recommendation_router)
app.include_router(assistant_router)


# ─── WebSocket endpoint ───────────────────────────────────────────────────────

@app.websocket("/ws/parking")
async def websocket_parking(websocket: WebSocket):
    """
    Real-time WebSocket feed.
    A message is pushed whenever the Pathway pipeline emits a new state —
    not on a fixed timer. This is a genuine real-time simulation.
    """
    await ws_manager.connect(websocket)
    try:
        # Send current state immediately on connect
        if state_manager.is_ready():
            snaps = state_manager.get_all()
            await websocket.send_text(json.dumps({
                "type":      "state_update",
                "timestamp": snaps[0].updated_at if snaps else "",
                "lots":      [s.to_dict() for s in snaps],
            }, default=str))

        # Keep connection alive until client disconnects
        while True:
            await websocket.receive_text()   # wait for any client message (ping)
    except WebSocketDisconnect:
        ws_manager.disconnect(websocket)


# ─── Health check ─────────────────────────────────────────────────────────────

@app.get("/health")
def health():
    return {
        "status":       "ok",
        "state_ready":  state_manager.is_ready(),
        "active_lots":  len(state_manager.get_lot_ids()),
        "db_connected": check_connection(),
    }


# ─── Run ──────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend.main:app", host=API_HOST, port=API_PORT, reload=True)

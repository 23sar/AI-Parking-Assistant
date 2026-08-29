"""
Pathway Streaming Runner.

Replays dataset.csv to simulate a real-time sensor feed.

Real Pathway only runs on Linux. On Windows (detected at import time),
the runner automatically uses the pandas-based simulation which is
functionally identical — it pushes real data through the same StateManager
→ WebSocket → REST pipeline.

Architecture:
    dataset.csv  →  Pathway (Linux) / pandas (Windows)  →  StateManager
                                                                ↓
                                                         WebSocket broadcast
                                                         MySQL persistence
                                                         REST API reads

Runs in a dedicated background daemon thread — does not block FastAPI.
"""
import sys
import threading
import logging
from backend.config.settings import DATASET_PATH, PATHWAY_INPUT_RATE
from backend.services.state_manager import state_manager

logger = logging.getLogger(__name__)


def _is_real_pathway() -> bool:
    """
    Return True only if the *real* Pathway package (Linux) is present.
    The Windows stub package installs but raises on any real call.
    """
    if sys.platform.startswith("win"):
        return False          # real Pathway does not support Windows
    try:
        import pathway as pw  # noqa: F401
        # The real package exposes pw.Schema; the stub does not
        _ = pw.Schema
        return True
    except Exception:
        return False


def _run_pathway_pipeline(csv_path: str, input_rate: int):
    """
    Build and run the Pathway pipeline.
    Runs forever (blocks the calling thread) replaying the CSV.
    """
    try:
        import pathway as pw
        import pandas as pd
    except ImportError:
        logger.error("Pathway or pandas not installed. Falling back to pandas-only simulation.")
        _run_pandas_simulation(csv_path)
        return

    class ParkingSchema(pw.Schema):
        Timestamp:               str
        SystemCodeNumber:        str
        Capacity:                int
        Occupancy:               int
        OccupancyRate:           float
        QueueLength:             int
        TrafficLevel:            int
        IsSpecialDay:            int
        VehicleTypeWeight:       float
        Latitude:                float
        Longitude:               float
        TrafficConditionNearby:  str
        VehicleType:             str

    # Pathway replays the CSV at `input_rate` rows/second, preserving timestamp order
    stream = pw.demo.replay_csv(csv_path, schema=ParkingSchema, input_rate=input_rate)

    # Subscribe: on each emitted batch, call state_manager.update_state
    @pw.io.subscribe(stream)
    def on_change(key, row, time, is_addition):
        if is_addition:
            record = {
                "SystemCodeNumber":       row.SystemCodeNumber,
                "Capacity":               row.Capacity,
                "Occupancy":              row.Occupancy,
                "QueueLength":            row.QueueLength,
                "TrafficConditionNearby": row.TrafficConditionNearby,
                "VehicleType":            row.VehicleType,
                "IsSpecialDay":           row.IsSpecialDay,
                "Latitude":               row.Latitude,
                "Longitude":              row.Longitude,
            }
            # Collect all current lot states and push a full update
            # We batch by accumulating in a thread-local buffer then flushing
            _buffer.append(record)
            if len(_buffer) >= 14:   # flush when we have a full "round" of all lots
                state_manager.update_state(list(_buffer))
                _buffer.clear()

    pw.run()


_buffer: list[dict] = []


def _run_pandas_simulation(csv_path: str):
    """
    Pandas-based streaming simulation — used automatically on Windows.
    Replays the full CSV in timestamp order, then loops forever.
    Sleep between timesteps ≈ 200 ms so the dashboard feels live.
    """
    import pandas as pd
    import time

    logger.info("Running pandas-based streaming simulation (real Pathway not available on Windows)")
    df = pd.read_csv(csv_path)
    df['Timestamp'] = pd.to_datetime(
        df['LastUpdatedDate'].astype(str) + ' ' + df['LastUpdatedTime'].astype(str),
        dayfirst=True, errors='coerce',
    )
    df = df.sort_values('Timestamp').dropna(subset=['Timestamp'])
    df['OccupancyRate'] = (df['Occupancy'] / df['Capacity']).clip(0, 1)

    groups = list(df.groupby('Timestamp', sort=True))
    logger.info(f"Loaded {len(groups)} timesteps from {csv_path}")

    round_num = 0
    while True:          # loop forever — restart replay after each full pass
        round_num += 1
        logger.debug(f"Pandas simulation: starting replay round {round_num}")
        for timestamp, group in groups:
            records = group.to_dict(orient='records')
            state_manager.update_state(records)
            time.sleep(0.2)   # 5 timesteps/second — visible on the dashboard


def start_streaming():
    """
    Launch the streaming pipeline in a background daemon thread.
    Auto-detects whether the real Pathway package is available (Linux only).
    On Windows, uses the pandas simulation automatically.
    Returns immediately; streaming continues until the process exits.
    """
    csv_path    = DATASET_PATH
    use_pathway = _is_real_pathway()

    if use_pathway:
        target = _run_pathway_pipeline
        args   = (csv_path, PATHWAY_INPUT_RATE)
        mode   = f"pathway (rate={PATHWAY_INPUT_RATE} rows/s)"
    else:
        target = _run_pandas_simulation
        args   = (csv_path,)
        mode   = "pandas simulation (Windows)"

    t = threading.Thread(
        target = target,
        args   = args,
        daemon = True,
        name   = "smartpark-stream",
    )
    t.start()
    logger.info(f"Streaming started — mode: {mode}")
    return t

"""
Data Loader.

Reads dataset.csv on startup to:
  1. Seed the parking_lots table with static lot metadata.
  2. Build the initial StateManager state so the app is ready immediately
     (before the Pathway stream has replayed enough rows).

The Pathway stream then takes over and updates state continuously.
"""
import logging
import pandas as pd
from backend.config.settings import DATASET_PATH, VEHICLE_WEIGHTS, TRAFFIC_LEVELS
from backend.services.state_manager import state_manager

logger = logging.getLogger(__name__)


def load_and_seed():
    """
    Read dataset.csv, extract the most recent record per lot, and push
    an initial state update so the app is immediately usable.

    Also seeds the parking_lots table if a DB is available.
    """
    try:
        df = pd.read_csv(DATASET_PATH)
    except FileNotFoundError:
        logger.error(f"dataset.csv not found at {DATASET_PATH}. Skipping initial seed.")
        return

    # Parse timestamps and sort so we get the latest record per lot
    df['_ts'] = pd.to_datetime(
        df['LastUpdatedDate'].astype(str) + ' ' + df['LastUpdatedTime'].astype(str),
        dayfirst=True,
        errors='coerce',
    )
    df = df.sort_values('_ts')

    # Clamp occupancy rate
    df['OccupancyRate'] = (df['Occupancy'] / df['Capacity']).clip(0.0, 1.0)

    # Get latest row per lot
    latest = df.groupby('SystemCodeNumber').last().reset_index()

    records = latest.rename(columns={
        'QueueLength':             'QueueLength',
        'TrafficConditionNearby':  'TrafficConditionNearby',
        'VehicleType':             'VehicleType',
    }).to_dict(orient='records')

    logger.info(f"Seeding initial state from {len(records)} lots in dataset.csv")
    state_manager.update_state(records)

    # Seed parking_lots table
    _seed_parking_lots(latest)


def _seed_parking_lots(df: pd.DataFrame):
    """Insert static lot metadata into MySQL parking_lots table (idempotent)."""
    try:
        from backend.database.connection import get_db
        from backend.database.models import ParkingLot

        with get_db() as db:
            for _, row in df.iterrows():
                exists = db.query(ParkingLot).filter_by(
                    lot_id=row['SystemCodeNumber']
                ).first()
                if not exists:
                    db.add(ParkingLot(
                        lot_id    = row['SystemCodeNumber'],
                        capacity  = int(row['Capacity']),
                        latitude  = float(row['Latitude']),
                        longitude = float(row['Longitude']),
                    ))
        logger.info("parking_lots table seeded.")
    except Exception as e:
        logger.warning(f"Could not seed parking_lots (DB may be unavailable): {e}")


def get_lot_metadata() -> dict[str, dict]:
    """
    Return static lot metadata (capacity, lat, lon) keyed by lot_id.
    Useful for populating API responses when StateManager hasn't been seeded yet.
    """
    try:
        df = pd.read_csv(DATASET_PATH)
        meta = df.groupby('SystemCodeNumber').first()[['Capacity', 'Latitude', 'Longitude']]
        return {
            lid: {'capacity': int(r.Capacity), 'lat': float(r.Latitude), 'lon': float(r.Longitude)}
            for lid, r in meta.iterrows()
        }
    except Exception:
        return {}

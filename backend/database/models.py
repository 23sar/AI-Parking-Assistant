"""SQLAlchemy ORM models for MySQL."""
from sqlalchemy import Column, Integer, Float, String, DateTime, Boolean, ForeignKey, JSON
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from backend.database.connection import Base


class ParkingLot(Base):
    """Static information about each parking lot."""
    __tablename__ = "parking_lots"

    id          = Column(Integer, primary_key=True, autoincrement=True)
    lot_id      = Column(String(64), unique=True, nullable=False, index=True)
    capacity    = Column(Integer, nullable=False)
    latitude    = Column(Float, nullable=False)
    longitude   = Column(Float, nullable=False)
    created_at  = Column(DateTime, server_default=func.now())

    states      = relationship("ParkingState",    back_populates="lot")
    pricings    = relationship("PricingHistory",  back_populates="lot")
    reroutings  = relationship("ReroutingEvent",  back_populates="source_lot",
                               foreign_keys="ReroutingEvent.source_lot_id")


class ParkingState(Base):
    """Time-series parking state snapshots from the streaming pipeline."""
    __tablename__ = "parking_states"

    id             = Column(Integer, primary_key=True, autoincrement=True)
    lot_id         = Column(String(64), ForeignKey("parking_lots.lot_id"), index=True)
    occupancy      = Column(Integer,  nullable=False)
    occupancy_rate = Column(Float,    nullable=False)
    queue_length   = Column(Integer,  nullable=False)
    traffic        = Column(String(16))
    vehicle_type   = Column(String(16))
    is_special_day = Column(Boolean,  default=False)
    recorded_at    = Column(DateTime, nullable=False, index=True)
    created_at     = Column(DateTime, server_default=func.now())

    lot = relationship("ParkingLot", back_populates="states")


class PricingHistory(Base):
    """Model outputs for each state snapshot."""
    __tablename__ = "pricing_history"

    id            = Column(Integer, primary_key=True, autoincrement=True)
    lot_id        = Column(String(64), ForeignKey("parking_lots.lot_id"), index=True)
    model1_price  = Column(Float, nullable=False)
    model2_price  = Column(Float, nullable=False)
    model3_price  = Column(Float, nullable=False)
    final_price   = Column(Float, nullable=False)
    recorded_at   = Column(DateTime, nullable=False, index=True)
    created_at    = Column(DateTime, server_default=func.now())

    lot = relationship("ParkingLot", back_populates="pricings")


class ReroutingEvent(Base):
    """Records every rerouting suggestion emitted by Model 3."""
    __tablename__ = "rerouting_events"

    id               = Column(Integer, primary_key=True, autoincrement=True)
    source_lot_id    = Column(String(64), ForeignKey("parking_lots.lot_id"), index=True)
    target_lot_id    = Column(String(64), nullable=False)
    source_occ_rate  = Column(Float)
    source_price     = Column(Float)
    target_price     = Column(Float)
    target_occ_rate  = Column(Float)
    reroute_score    = Column(Float)
    recorded_at      = Column(DateTime, nullable=False, index=True)
    created_at       = Column(DateTime, server_default=func.now())

    source_lot = relationship("ParkingLot", back_populates="reroutings",
                               foreign_keys=[source_lot_id])

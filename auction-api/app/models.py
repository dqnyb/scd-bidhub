from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, Text, UniqueConstraint, func, text
from sqlalchemy.orm import Mapped, mapped_column

from .db import Base


class UserProfile(Base):
    __tablename__ = "user_profiles"
    __table_args__ = (CheckConstraint("role IN ('licitator', 'vanzator', 'admin')", name="ck_user_role"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    keycloak_sub: Mapped[str] = mapped_column(String(64), unique=True)
    username: Mapped[str] = mapped_column(String(100))
    email: Mapped[str | None] = mapped_column(String(200))
    role: Mapped[str] = mapped_column(String(20))
    is_suspended: Mapped[bool] = mapped_column(default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Lot(Base):
    __tablename__ = "lots"
    __table_args__ = (
        CheckConstraint("status IN ('DRAFT', 'OPEN', 'SOLD', 'CLOSED', 'CANCELLED')", name="ck_lot_status"),
        CheckConstraint("start_price > 0 AND min_increment > 0", name="ck_lot_prices"),
        CheckConstraint("current_price >= start_price", name="ck_lot_current_price"),
        CheckConstraint("opens_at IS NULL OR closes_at > opens_at", name="ck_lot_dates"),
        CheckConstraint("NOT allow_offers OR min_offer IS NOT NULL", name="ck_lot_offers"),
        Index("ix_lots_status_closes_at", "status", "closes_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    seller_id: Mapped[int] = mapped_column(ForeignKey("user_profiles.id"))
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default="")
    category: Mapped[str] = mapped_column(String(50))
    start_price: Mapped[int]
    min_increment: Mapped[int]
    current_price: Mapped[int]
    leader_id: Mapped[int | None] = mapped_column(ForeignKey("user_profiles.id"))
    status: Mapped[str] = mapped_column(String(10), default="DRAFT")
    opens_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    closes_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    allow_offers: Mapped[bool] = mapped_column(default=False)
    min_offer: Mapped[int | None]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Bid(Base):
    __tablename__ = "bids"
    __table_args__ = (UniqueConstraint("lot_id", "amount", name="uq_bid_lot_amount"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    lot_id: Mapped[int] = mapped_column(ForeignKey("lots.id"), index=True)
    bidder_id: Mapped[int] = mapped_column(ForeignKey("user_profiles.id"), index=True)
    amount: Mapped[int]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class DirectOffer(Base):
    __tablename__ = "direct_offers"
    __table_args__ = (
        CheckConstraint("status IN ('PENDING', 'ACCEPTED', 'REJECTED', 'EXPIRED')", name="ck_offer_status"),
        Index(
            "uq_offer_pending",
            "lot_id",
            "buyer_id",
            unique=True,
            postgresql_where=text("status = 'PENDING'"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    lot_id: Mapped[int] = mapped_column(ForeignKey("lots.id"))
    buyer_id: Mapped[int] = mapped_column(ForeignKey("user_profiles.id"))
    amount: Mapped[int]
    status: Mapped[str] = mapped_column(String(10), default="PENDING")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ProcessedEvent(Base):
    __tablename__ = "processed_events"

    event_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    handler: Mapped[str] = mapped_column(String(50))
    processed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

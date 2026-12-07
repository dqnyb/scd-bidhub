from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..auth import current_user
from ..db import get_db
from ..models import Bid, Lot, UserProfile
from ..schemas import BidOut, BidPage, LotPage, ProfileOut

router = APIRouter(prefix="/api/v1/me", tags=["profil"])


@router.get("", response_model=ProfileOut)
def me(user: UserProfile = Depends(current_user)):
    return user


@router.get("/bids", response_model=BidPage)
def my_bids(
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    user: UserProfile = Depends(current_user),
    db: Session = Depends(get_db),
):
    total = db.scalar(select(func.count(Bid.id)).where(Bid.bidder_id == user.id))
    bids = db.scalars(
        select(Bid).where(Bid.bidder_id == user.id).order_by(Bid.created_at.desc()).offset((page - 1) * size).limit(size)
    ).all()
    items = [
        BidOut(id=b.id, lot_id=b.lot_id, bidder_id=b.bidder_id, bidder=user.username, amount=b.amount, created_at=b.created_at)
        for b in bids
    ]
    return BidPage(items=items, page=page, size=size, total=total)


@router.get("/wins", response_model=LotPage)
def my_wins(
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    user: UserProfile = Depends(current_user),
    db: Session = Depends(get_db),
):
    query = select(Lot).where(Lot.leader_id == user.id, Lot.status.in_(["CLOSED", "SOLD"]))
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    items = db.scalars(query.order_by(Lot.closes_at.desc()).offset((page - 1) * size).limit(size)).all()
    return LotPage(items=items, page=page, size=size, total=total)

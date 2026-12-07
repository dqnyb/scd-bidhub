from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, update
from sqlalchemy.orm import Session

from ..auth import current_user
from ..db import get_db
from ..models import Bid, Lot, UserProfile
from ..schemas import BidIn, BidOut

router = APIRouter(prefix="/api/v1/lots", tags=["oferte"])


@router.post("/{lot_id}/bids", response_model=BidOut, status_code=201)
def place_bid(lot_id: int, body: BidIn, user: UserProfile = Depends(current_user), db: Session = Depends(get_db)):
    lot = db.get(Lot, lot_id)
    if lot is None or lot.status == "DRAFT":
        raise HTTPException(404, "Lotul nu exista")
    if lot.seller_id == user.id:
        raise HTTPException(403, "Nu poti licita pe propriul lot")

    accepted = db.execute(
        update(Lot)
        .where(
            Lot.id == lot_id,
            Lot.status == "OPEN",
            Lot.closes_at > func.now(),
            Lot.current_price + Lot.min_increment <= body.amount,
        )
        .values(current_price=body.amount, leader_id=user.id)
        .returning(Lot.current_price, Lot.leader_id)
        .execution_options(synchronize_session=False)
    ).first()

    if accepted is None:
        db.rollback()
        raise HTTPException(409, "Oferta este prea mica sau licitatia nu mai este deschisa")

    bid = Bid(lot_id=lot_id, bidder_id=user.id, amount=body.amount)
    db.add(bid)
    db.commit()
    db.refresh(bid)
    return BidOut(
        id=bid.id,
        lot_id=bid.lot_id,
        bidder_id=bid.bidder_id,
        bidder=user.username,
        amount=bid.amount,
        created_at=bid.created_at,
    )

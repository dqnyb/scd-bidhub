from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from ..auth import current_user, optional_user, require_role
from ..db import get_db
from ..models import Bid, Lot, UserProfile
from ..schemas import BidOut, BidPage, LotIn, LotOut, LotPage, LotPatch

router = APIRouter(prefix="/api/v1/lots", tags=["loturi"])


def find_lot(db: Session, lot_id: int, user: UserProfile | None) -> Lot:
    lot = db.get(Lot, lot_id)
    if lot is None:
        raise HTTPException(404, "Lotul nu exista")
    if lot.status == "DRAFT" and (user is None or (user.id != lot.seller_id and user.role != "admin")):
        raise HTTPException(404, "Lotul nu exista")
    return lot


def change_lot(db: Session, lot_id: int, conditions: list, **values) -> bool:
    stmt = (
        update(Lot)
        .where(Lot.id == lot_id, *conditions)
        .values(**values)
        .execution_options(synchronize_session=False)
    )
    return db.execute(stmt).rowcount == 1


@router.get("", response_model=LotPage)
def list_lots(
    q: str | None = None,
    category: str | None = None,
    status: Literal["OPEN", "SOLD", "CLOSED", "CANCELLED"] | None = None,
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    query = select(Lot).where(Lot.status != "DRAFT")
    if q:
        query = query.where(Lot.title.ilike(f"%{q}%"))
    if category:
        query = query.where(Lot.category == category)
    if status:
        query = query.where(Lot.status == status)
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    items = db.scalars(query.order_by(Lot.closes_at, Lot.id).offset((page - 1) * size).limit(size)).all()
    return LotPage(items=items, page=page, size=size, total=total)


@router.get("/{lot_id}", response_model=LotOut)
def get_lot(lot_id: int, user: UserProfile | None = Depends(optional_user), db: Session = Depends(get_db)):
    return find_lot(db, lot_id, user)


@router.get("/{lot_id}/bids", response_model=BidPage)
def list_bids(
    lot_id: int,
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    user: UserProfile | None = Depends(optional_user),
    db: Session = Depends(get_db),
):
    find_lot(db, lot_id, user)
    total = db.scalar(select(func.count(Bid.id)).where(Bid.lot_id == lot_id))
    rows = db.execute(
        select(Bid, UserProfile.username)
        .join(UserProfile, UserProfile.id == Bid.bidder_id)
        .where(Bid.lot_id == lot_id)
        .order_by(Bid.amount.desc())
        .offset((page - 1) * size)
        .limit(size)
    ).all()
    items = [
        BidOut(id=b.id, lot_id=b.lot_id, bidder_id=b.bidder_id, bidder=name, amount=b.amount, created_at=b.created_at)
        for b, name in rows
    ]
    return BidPage(items=items, page=page, size=size, total=total)


@router.post("", response_model=LotOut, status_code=201)
def create_lot(body: LotIn, user: UserProfile = Depends(require_role("vanzator")), db: Session = Depends(get_db)):
    if body.closes_at <= datetime.now(timezone.utc):
        raise HTTPException(400, "Ora de inchidere trebuie sa fie in viitor")
    lot = Lot(**body.model_dump(), seller_id=user.id, current_price=body.start_price, status="DRAFT")
    db.add(lot)
    db.commit()
    db.refresh(lot)
    return lot


@router.patch("/{lot_id}", response_model=LotOut)
def patch_lot(lot_id: int, body: LotPatch, user: UserProfile = Depends(current_user), db: Session = Depends(get_db)):
    lot = find_lot(db, lot_id, user)
    if lot.seller_id != user.id and user.role != "admin":
        raise HTTPException(403, "Lotul nu iti apartine")

    data = body.model_dump(exclude_unset=True)
    status = data.pop("status", None)
    if "closes_at" in data and data["closes_at"] <= datetime.now(timezone.utc):
        raise HTTPException(400, "Ora de inchidere trebuie sa fie in viitor")

    if data and not change_lot(db, lot_id, [Lot.status == "DRAFT"], **data):
        raise HTTPException(409, "Doar un lot in starea DRAFT poate fi modificat")

    if status == "OPEN" and not change_lot(
        db, lot_id, [Lot.status == "DRAFT", Lot.closes_at > func.now()], status="OPEN", opens_at=func.now()
    ):
        raise HTTPException(409, "Lotul nu este in starea DRAFT sau ora de inchidere a trecut")

    if status == "CANCELLED" and not change_lot(
        db, lot_id, [Lot.status.in_(["DRAFT", "OPEN"]), Lot.leader_id.is_(None)], status="CANCELLED"
    ):
        raise HTTPException(409, "Lotul are deja oferte sau nu mai este deschis")

    db.commit()
    db.refresh(lot)
    return lot

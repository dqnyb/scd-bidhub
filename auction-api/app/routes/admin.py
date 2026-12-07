from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import update
from sqlalchemy.orm import Session

from ..auth import require_role
from ..db import get_db
from ..models import Lot, UserProfile
from ..schemas import AdminLotPatch, AdminUserPatch, LotOut, ProfileOut

router = APIRouter(prefix="/api/v1/admin", tags=["admin"])


@router.patch("/lots/{lot_id}", response_model=LotOut)
def suspend_lot(
    lot_id: int, body: AdminLotPatch, admin: UserProfile = Depends(require_role("admin")), db: Session = Depends(get_db)
):
    lot = db.get(Lot, lot_id)
    if lot is None:
        raise HTTPException(404, "Lotul nu exista")
    changed = db.execute(
        update(Lot)
        .where(Lot.id == lot_id, Lot.status.in_(["DRAFT", "OPEN"]))
        .values(status=body.status)
        .execution_options(synchronize_session=False)
    ).rowcount
    if changed == 0:
        raise HTTPException(409, "Lotul nu mai este deschis")
    db.commit()
    db.refresh(lot)
    return lot


@router.patch("/users/{user_id}", response_model=ProfileOut)
def suspend_user(
    user_id: int, body: AdminUserPatch, admin: UserProfile = Depends(require_role("admin")), db: Session = Depends(get_db)
):
    user = db.get(UserProfile, user_id)
    if user is None:
        raise HTTPException(404, "Utilizatorul nu exista")
    if user.id == admin.id:
        raise HTTPException(409, "Nu te poti suspenda singur")
    user.is_suspended = body.is_suspended
    db.commit()
    return user

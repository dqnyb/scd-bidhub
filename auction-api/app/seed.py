import logging
import time
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select, text
from sqlalchemy.exc import OperationalError

from .db import Base, SessionLocal, engine
from .models import Bid, Lot, UserProfile

log = logging.getLogger("uvicorn.error")


def wait_for_db(attempts: int = 30):
    for i in range(attempts):
        try:
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            return
        except OperationalError:
            log.info("auction-db nu raspunde inca, incercarea %s", i + 1)
            time.sleep(2)
    raise RuntimeError("auction-db nu este disponibila")


def seed(db):
    now = datetime.now(timezone.utc)
    v1 = UserProfile(keycloak_sub="a0000000-0000-4000-8000-000000000002", username="vanzator1", email="vanzator1@bidhub.test", role="vanzator")
    v2 = UserProfile(keycloak_sub="a0000000-0000-4000-8000-000000000003", username="vanzator2", email="vanzator2@bidhub.test", role="vanzator")
    l2 = UserProfile(keycloak_sub="a0000000-0000-4000-8000-000000000005", username="licitator2", email="licitator2@bidhub.test", role="licitator")
    db.add_all([v1, v2, l2])
    db.flush()

    def lot(seller, title, category, start, step, status, closes_in, **extra):
        opened = None if status == "DRAFT" else now - timedelta(days=2)
        return Lot(
            seller_id=seller.id,
            title=title,
            description=extra.pop("description", ""),
            category=category,
            start_price=start,
            min_increment=step,
            current_price=extra.pop("current_price", start),
            status=status,
            opens_at=opened,
            closes_at=now + closes_in,
            **extra,
        )

    ceas = lot(v1, "Ceas Omega Seamaster 1968", "ceasuri", 500, 50, "OPEN", timedelta(days=7),
               description="Ceas mecanic, functional, cutie originala", allow_offers=True, min_offer=2000)
    chitara = lot(v1, "Chitara Fender Stratocaster", "instrumente", 1500, 100, "OPEN", timedelta(days=3),
                  current_price=1600, leader_id=l2.id)
    bicicleta = lot(v2, "Bicicleta Pegas 1985", "vehicule", 300, 25, "OPEN", timedelta(minutes=5))
    zenit = lot(v1, "Aparat foto Zenit E", "foto", 200, 20, "DRAFT", timedelta(days=5))
    tablou = lot(v2, "Tablou ulei peisaj de munte", "arta", 800, 50, "CLOSED", timedelta(days=-1),
                 current_price=900, leader_id=l2.id)
    vaza = lot(v2, "Vaza Murano", "decoratiuni", 400, 20, "CANCELLED", timedelta(days=4))
    db.add_all([ceas, chitara, bicicleta, zenit, tablou, vaza])
    db.flush()

    db.add_all([
        Bid(lot_id=chitara.id, bidder_id=l2.id, amount=1600),
        Bid(lot_id=tablou.id, bidder_id=l2.id, amount=850),
        Bid(lot_id=tablou.id, bidder_id=l2.id, amount=900),
    ])


def init_db():
    wait_for_db()
    with SessionLocal() as db:
        db.execute(text("SELECT pg_advisory_xact_lock(4242)"))
        Base.metadata.create_all(db.connection())
        if db.scalar(select(func.count(Lot.id))) == 0:
            seed(db)
            log.info("date demonstrative adaugate")
        db.commit()

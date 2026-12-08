import logging
import os
import socket
import time
from datetime import datetime

import redis
from sqlalchemy import DateTime, String, create_engine, func, update
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("auction-worker")

DB_URL = "postgresql+psycopg://{}:{}@{}:{}/{}".format(
    os.environ["DB_USER"],
    os.environ["DB_PASSWORD"],
    os.environ["DB_HOST"],
    os.environ.get("DB_PORT", "5432"),
    os.environ["DB_NAME"],
)
INTERVAL = int(os.environ.get("CLOSE_INTERVAL", "10"))
LOCK_KEY = "lock:closer"
ME = socket.gethostname()

engine = create_engine(DB_URL, pool_pre_ping=True)
cache = redis.Redis(host=os.environ["REDIS_HOST"], port=int(os.environ.get("REDIS_PORT", "6379")), socket_timeout=2)
release_lock = cache.register_script(
    "if redis.call('get', KEYS[1]) == ARGV[1] then return redis.call('del', KEYS[1]) end return 0"
)


class Base(DeclarativeBase):
    pass


class Lot(Base):
    __tablename__ = "lots"

    id: Mapped[int] = mapped_column(primary_key=True)
    leader_id: Mapped[int | None]
    status: Mapped[str] = mapped_column(String(10))
    closes_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


def take_lock() -> tuple[bool, bool]:
    try:
        return bool(cache.set(LOCK_KEY, ME, nx=True, ex=30)), True
    except redis.RedisError:
        log.warning("redis indisponibil, inchid loturile fara lock")
        return True, False


def close_expired():
    with Session(engine) as db:
        closed = db.execute(
            update(Lot)
            .where(Lot.status == "OPEN", Lot.closes_at <= func.now())
            .values(status="CLOSED")
            .returning(Lot.id, Lot.leader_id)
            .execution_options(synchronize_session=False)
        ).all()
        db.commit()
    for lot_id, leader_id in closed:
        log.info("%s a inchis lotul %s, castigator %s", ME, lot_id, leader_id)


def main():
    log.info("%s pornit, verific loturile expirate la %s secunde", ME, INTERVAL)
    while True:
        try:
            got_lock, locked = take_lock()
            if got_lock:
                close_expired()
                if locked:
                    release_lock(keys=[LOCK_KEY], args=[ME])
        except Exception as exc:
            log.warning("runda de inchidere a esuat: %s", exc)
        time.sleep(INTERVAL)


if __name__ == "__main__":
    main()

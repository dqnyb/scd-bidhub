import socket
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import text

from .config import KEYCLOAK_CLIENT_ID
from .db import engine
from .routes import admin, bids, lots, me
from .seed import init_db

REPLICA = socket.gethostname()


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="BidHub API",
    version="1.0",
    lifespan=lifespan,
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
    swagger_ui_oauth2_redirect_url="/api/docs/oauth2-redirect",
    swagger_ui_init_oauth={"clientId": KEYCLOAK_CLIENT_ID, "usePkceWithAuthorizationCodeGrant": True},
)

for module in (lots, bids, me, admin):
    app.include_router(module.router)


@app.middleware("http")
async def replica_header(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Replica"] = REPLICA
    return response


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    return JSONResponse(status_code=400, content={"detail": jsonable_encoder(exc.errors())})


@app.get("/health", include_in_schema=False)
def health():
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
    return {"status": "ok", "replica": REPLICA}

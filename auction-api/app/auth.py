import jwt
from fastapi import Depends, HTTPException
from fastapi.security import OAuth2AuthorizationCodeBearer
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from .config import ISSUER, JWKS_URL, JWT_AUDIENCE
from .db import get_db
from .models import UserProfile

ROLES = ("admin", "vanzator", "licitator")

jwks = jwt.PyJWKClient(JWKS_URL, cache_keys=True, lifespan=3600)

oauth2 = OAuth2AuthorizationCodeBearer(
    authorizationUrl=f"{ISSUER}/protocol/openid-connect/auth",
    tokenUrl=f"{ISSUER}/protocol/openid-connect/token",
    auto_error=False,
)


def decode_token(token: str) -> dict:
    try:
        key = jwks.get_signing_key_from_jwt(token).key
        return jwt.decode(token, key, algorithms=["RS256"], audience=JWT_AUDIENCE, issuer=ISSUER)
    except jwt.PyJWKClientConnectionError:
        raise HTTPException(503, "Serviciul de autentificare nu raspunde")
    except jwt.PyJWTError:
        raise HTTPException(401, "Token invalid sau expirat", headers={"WWW-Authenticate": "Bearer"})


def role_from_claims(claims: dict) -> str:
    roles = claims.get("realm_access", {}).get("roles", [])
    for role in ROLES:
        if role in roles:
            return role
    return "licitator"


def load_profile(claims: dict, db: Session) -> UserProfile:
    sub = claims["sub"]
    role = role_from_claims(claims)
    user = db.scalar(select(UserProfile).where(UserProfile.keycloak_sub == sub))
    if user is None:
        db.execute(
            insert(UserProfile)
            .values(
                keycloak_sub=sub,
                username=claims.get("preferred_username", sub),
                email=claims.get("email"),
                role=role,
            )
            .on_conflict_do_nothing(index_elements=["keycloak_sub"])
        )
        db.commit()
        user = db.scalar(select(UserProfile).where(UserProfile.keycloak_sub == sub))
    if user.role != role:
        user.role = role
        db.commit()
    return user


def optional_user(token: str | None = Depends(oauth2), db: Session = Depends(get_db)) -> UserProfile | None:
    if token is None:
        return None
    return load_profile(decode_token(token), db)


def current_user(user: UserProfile | None = Depends(optional_user)) -> UserProfile:
    if user is None:
        raise HTTPException(401, "Lipseste token-ul", headers={"WWW-Authenticate": "Bearer"})
    if user.is_suspended:
        raise HTTPException(403, "Contul este suspendat")
    return user


def require_role(*roles: str):
    def check(user: UserProfile = Depends(current_user)) -> UserProfile:
        if user.role != "admin" and user.role not in roles:
            raise HTTPException(403, "Rol insuficient")
        return user

    return check

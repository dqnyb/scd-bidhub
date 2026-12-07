import os

DB_URL = "postgresql+psycopg://{}:{}@{}:{}/{}".format(
    os.environ["DB_USER"],
    os.environ["DB_PASSWORD"],
    os.environ["DB_HOST"],
    os.environ.get("DB_PORT", "5432"),
    os.environ["DB_NAME"],
)

KEYCLOAK_INTERNAL_URL = os.environ["KEYCLOAK_INTERNAL_URL"]
KEYCLOAK_PUBLIC_URL = os.environ["KEYCLOAK_PUBLIC_URL"]
KEYCLOAK_REALM = os.environ.get("KEYCLOAK_REALM", "bidhub")
KEYCLOAK_CLIENT_ID = os.environ.get("KEYCLOAK_CLIENT_ID", "bidhub-web")
JWT_AUDIENCE = os.environ.get("JWT_AUDIENCE", "bidhub-api")

ISSUER = f"{KEYCLOAK_PUBLIC_URL}/realms/{KEYCLOAK_REALM}"
JWKS_URL = f"{KEYCLOAK_INTERNAL_URL}/realms/{KEYCLOAK_REALM}/protocol/openid-connect/certs"

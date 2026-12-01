"""Verify the shared bearer contract independently of traditional endpoints."""  # The database owns current identity.
import os  # Read the agreed signing configuration.
from typing import Any, Literal  # Type verified identity.
import jwt  # Verify signed tokens.
from jwt import InvalidTokenError  # Translate invalid credentials.
from pydantic import BaseModel  # Validate public identity fields.
from agent_database.connection import connect_database  # Own agent connections.
from agent_services.errors import ServiceError  # Own agent failures.
from agent_services.settings import load_local_settings  # Own configuration loading.


class Account(BaseModel):  # Return only non-secret account details.
    account_id: int  # Identify the application account.
    name: str  # Display the account name.
    email: str  # Return the normalized email.
    role: Literal["customer", "seller"]  # Limit application roles.
    store_id: int | None = None  # Identify a newly created seller store.


def token_settings() -> tuple[str, int]:  # Fail closed on absent signing configuration.
    load_local_settings()  # Prefer deployment variables.
    secret: str = os.environ.get("APP_JWT_SECRET", "")  # Never reuse the reader signing key.
    minutes: int = int(os.environ.get("APP_ACCESS_TOKEN_MINUTES", "60"))  # Default to one hour.
    if len(secret.encode("utf-8")) < 32 or minutes <= 0:  # Require explicit valid configuration.
        raise RuntimeError("Configure APP_JWT_SECRET with at least 32 bytes and a positive APP_ACCESS_TOKEN_MINUTES.")  # Omit secret values.
    return secret, minutes  # Return validated settings.


def verify_token(token: str) -> Account:  # Resolve identity from a verified subject.
    secret, _ = token_settings()  # Keep configuration failures distinct from token errors.
    try:  # Verify all required claims and the fixed algorithm.
        claims: dict[str, Any] = jwt.decode(token, secret, algorithms=["HS256"], audience="project-a", issuer="project-a-backend", options={"require": ["sub", "iat", "exp"]})  # Reject expired and altered tokens.
        account_id: int = int(claims["sub"])  # Read only the verified subject.
        if account_id <= 0:  # Require a positive account ID.
            raise ValueError("Invalid subject")  # Translate the malformed claim below.
    except (InvalidTokenError, ValueError, TypeError):  # Avoid disclosing token content.
        raise ServiceError(401, "invalid_token", "A valid access token is required.") from None  # Return a stable safe error.
    with connect_database() as connection:  # Resolve current role and account existence.
        row: dict[str, Any] | None = connection.execute("SELECT account_id, name, email, role FROM public.account WHERE account_id = %s", (account_id,)).fetchone()  # Never trust request-supplied roles.
    if row is None or row["role"] not in ("customer", "seller"):  # Reject removed or invalid accounts.
        raise ServiceError(401, "invalid_token", "A valid access token is required.")  # Hide account existence.
    return Account.model_validate(row)  # Return authoritative identity.


def verify_authorization(authorization: str | None) -> Account:  # Share bearer parsing across server interfaces.
    scheme, _, token = (authorization or "").partition(" ")  # Split the authorization header once.
    if scheme.lower() != "bearer" or not token.strip():  # Require a bearer credential.
        raise ServiceError(401, "invalid_token", "A valid access token is required.")  # Reject missing credentials.
    return verify_token(token.strip())  # Use the shared verification implementation.

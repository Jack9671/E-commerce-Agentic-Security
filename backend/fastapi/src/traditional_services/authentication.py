"""Register accounts and verify signed application access tokens."""  # Share identity verification across HTTP interfaces.

import os  # Read a signing secret separate from database reader claims.
from datetime import datetime, timedelta, timezone  # Issue bounded access tokens.
from decimal import Decimal  # Allocate the fixed starting wallet balance exactly.
from typing import Any, Literal  # Type public account details.
import jwt  # Sign and verify JSON Web Tokens.
from jwt import InvalidTokenError  # Reject expired and altered tokens consistently.
from pwdlib import PasswordHash  # Use the recommended Argon2 password hasher.
from pwdlib.exceptions import UnknownHashError  # Reject synthetic password placeholders.
from pydantic import BaseModel  # Describe account data without password hashes.
from psycopg.errors import UniqueViolation  # Translate concurrent duplicate registration.
from traditional_database.connection import connect_database  # Keep registration transactional.
from traditional_services.errors import ServiceError  # Expose safe authentication failures.
from traditional_services.settings import load_local_settings  # Load optional source-local settings.

_passwords: PasswordHash = PasswordHash.recommended()  # Use Argon2 for new passwords.
_dummy_hash: str = _passwords.hash("invalid-account-timing-placeholder")  # Verify a hash for unknown accounts too.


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


def signup(*, name: str, email: str, password: str, role: Literal["customer", "seller"], store_name: str | None = None, store_address: str | None = None, seller_notes: str | None = None) -> Account:  # Create the account aggregate atomically.
    normalized_email: str = email.strip().casefold()  # Match login normalization.
    password_hash: str = _passwords.hash(password)  # Hash outside the transaction.
    try:  # Translate only expected duplicate-email failures.
        with connect_database() as connection:  # Roll back incomplete subtype creation.
            with connection.cursor() as cursor:  # Use parameterized database operations.
                cursor.execute("SELECT 1 FROM public.account WHERE lower(email) = %s LIMIT 1", (normalized_email,))  # Recognize older mixed-case emails.
                if cursor.fetchone() is not None:  # Reject an existing email.
                    raise ServiceError(409, "email_registered", "This email is already registered.")  # Leave the database unchanged.
                cursor.execute("INSERT INTO public.account (name, email, password_hash, role) VALUES (%s, %s, %s, %s) RETURNING account_id, name, email, role", (name, normalized_email, password_hash, role))  # Allocate the ID in PostgreSQL.
                row: dict[str, Any] = cursor.fetchone()  # Capture public details.
                if role == "customer":  # Provision the agreed starting balance for new customers only.
                    cursor.execute("INSERT INTO public.customer (customer_id, wallet_balance_vnd) VALUES (%s, %s)", (row["account_id"], Decimal("10000000.00")))  # Never accept a client-supplied balance.
                else:  # Create a new store for this seller.
                    cursor.execute("INSERT INTO public.store (name, address, seller_notes) VALUES (%s, %s, %s) RETURNING store_id", (store_name, store_address, seller_notes))  # Never claim an existing store.
                    row["store_id"] = cursor.fetchone()["store_id"]  # Capture the new store ID.
                    cursor.execute("INSERT INTO public.seller (seller_id, store_id) VALUES (%s, %s)", (row["account_id"], row["store_id"]))  # Bind seller and store.
        return Account.model_validate(row)  # Return only committed public data.
    except UniqueViolation as error:  # Handle simultaneous registration safely.
        if error.diag.constraint_name == "account_email_key":  # Translate only email uniqueness failures.
            raise ServiceError(409, "email_registered", "This email is already registered.") from None  # Omit database exception text.
        raise  # Let the HTTP layer sanitize other failures.


def login(*, email: str, password: str, expected_role: Literal["customer", "seller"] | None = None) -> dict[str, Any]:  # Verify credentials before checking the selected portal.
    with connect_database() as connection:  # Read the authoritative account.
        rows: list[dict[str, Any]] = connection.execute("SELECT account_id, name, email, role, password_hash FROM public.account WHERE lower(email) = %s", (email.strip().casefold(),)).fetchall()  # Reject ambiguous legacy matches.
    row: dict[str, Any] | None = rows[0] if len(rows) == 1 else None  # Require one account match.
    try:  # Reject placeholder and malformed password hashes.
        verified: bool = _passwords.verify(password, row["password_hash"] if row is not None else _dummy_hash)  # Never compare plaintext passwords.
    except (UnknownHashError, ValueError):  # Treat unsupported hashes as invalid credentials.
        verified = False  # Require proper password provisioning.
    if row is None or not verified or row["role"] not in ("customer", "seller"):  # Verify credentials and role.
        raise ServiceError(401, "invalid_credentials", "Invalid email or password.")  # Avoid account enumeration details.
    account: Account = Account.model_validate(row)  # Drop the password hash.
    if expected_role is not None and account.role != expected_role:  # Avoid revealing roles before password verification.
        raise ServiceError(403, "wrong_role", f"This endpoint is restricted to {expected_role} accounts.")  # Reject the wrong portal.
    return issue_token(account)  # Preserve the legacy login response.


def issue_token(account: Account) -> dict[str, Any]:  # Issue credentials for an already verified or newly registered account.
    secret, minutes = token_settings()  # Read the configured lifetime.
    now: datetime = datetime.now(timezone.utc)  # Use an absolute clock.
    token: str = jwt.encode({"sub": str(account.account_id), "iat": now, "exp": now + timedelta(minutes=minutes), "iss": "project-a-backend", "aud": "project-a"}, secret, algorithm="HS256")  # Sign identity without credentials.
    return {"access_token": token, "token_type": "bearer", "expires_in": minutes * 60, "account": account.model_dump(exclude_none=True)}  # Return the login contract.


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
